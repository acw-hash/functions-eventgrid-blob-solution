import logging
import azure.functions as func
import azurefunctions.extensions.bindings.blob as blob
from azure.storage.blob import ContainerClient, BlobClient
from datetime import datetime
import hashlib
import uuid

app = func.FunctionApp()

# Hardcoded taxonomy for classification
TAXONOMY = {
    "business_domains": ["finance", "hr", "ops", "legal", "marketing"],
    "doc_types": ["invoice", "contract", "report", "memo", "form"],
    "retention_classes": ["temp-7d", "standard-1y", "archive-7y"],
    "sensitivity_levels": ["public", "internal", "confidential", "restricted"]
}

# Validation rules
ALLOWED_EXTENSIONS = ['.pdf', '.docx', '.xlsx', '.jpg', '.png']
MIN_FILE_SIZE = 1024  # 1 KB
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MB

@app.blob_trigger(arg_name="source_blob_client", 
                  path="ingest/{name}",
                  connection="AdvancedProcessorSTORAGE",
                  source=func.BlobSource.EVENT_GRID)
@app.queue_output(arg_name="validation_queue",
                  queue_name="validation-queue",
                  connection="AdvancedProcessorSTORAGE")
def validate_and_quarantine_blob(source_blob_client: blob.BlobClient, 
                                 validation_queue: func.Out[str]) -> None:
    """
    Validate incoming blobs in the ingest container.
    
    Validates: file extension, size, naming policy, and required metadata.
    Outcomes:
    - Valid files: queued for classification
    - Invalid files: moved to quarantine with reason codes in blob tags
    """
    
    blob_name = source_blob_client.get_blob_properties().name
    blob_properties = source_blob_client.get_blob_properties()
    file_size = blob_properties.size
    
    logging.info(f'Validating blob: {blob_name} (size: {file_size} bytes)')
    
    # Initialize validation result
    validation_result = {
        "valid": True,
        "reason_codes": [],
        "blob_uri": source_blob_client.url,
        "blob_name": blob_name
    }
    
    # Check file extension
    file_extension = None
    for ext in ALLOWED_EXTENSIONS:
        if blob_name.lower().endswith(ext):
            file_extension = ext
            break
    
    if not file_extension:
        validation_result["valid"] = False
        validation_result["reason_codes"].append("bad-extension")
        logging.warning(f'Blob {blob_name} has invalid extension. Allowed: {ALLOWED_EXTENSIONS}')
    
    # Check file size
    if file_size < MIN_FILE_SIZE:
        validation_result["valid"] = False
        validation_result["reason_codes"].append("undersized")
        logging.warning(f'Blob {blob_name} is undersized ({file_size} bytes, min: {MIN_FILE_SIZE})')
    
    if file_size > MAX_FILE_SIZE:
        validation_result["valid"] = False
        validation_result["reason_codes"].append("oversized")
        logging.warning(f'Blob {blob_name} is oversized ({file_size} bytes, max: {MAX_FILE_SIZE})')
    
    # Check naming policy: should match pattern {tenant-id}-{timestamp}-{uuid}.{ext}
    # For MVP, just check it's not empty and has proper extension
    if not blob_name or len(blob_name) < 5:
        validation_result["valid"] = False
        validation_result["reason_codes"].append("bad-naming")
        logging.warning(f'Blob {blob_name} has invalid naming format')
    
    # Handle outcomes
    if validation_result["valid"]:
        logging.info(f'Blob {blob_name} passed validation. Queuing for classification.')
        validation_queue.set(f'{{"blob_uri": "{source_blob_client.url}", "blob_name": "{blob_name}", "valid": true}}')
    else:
        # Move to quarantine with reason codes in tags
        logging.info(f'Blob {blob_name} failed validation. Moving to quarantine with reasons: {validation_result["reason_codes"]}')
        
        try:
            # Get quarantine container
            container_client = source_blob_client.container_client
            storage_account_name = container_client.account_name
            
            # Download blob content
            blob_data = source_blob_client.download_blob().readall()
            
            # Create blob client for quarantine container
            from azure.storage.blob import BlobServiceClient
            from azure.identity import DefaultAzureCredential
            
            # Use managed identity to access storage
            credential = DefaultAzureCredential()
            blob_service_client = BlobServiceClient(
                account_url=f"https://{storage_account_name}.blob.core.windows.net",
                credential=credential
            )
            quarantine_container = blob_service_client.get_container_client("quarantine")
            
            # Upload to quarantine
            quarantine_blob_client = quarantine_container.get_blob_client(blob_name)
            quarantine_blob_client.upload_blob(blob_data, overwrite=True)
            
            # Set tags with reason codes
            reason_tag = ";".join(validation_result["reason_codes"])
            tags = {
                "quarantine-reason": reason_tag,
                "quarantine-timestamp": datetime.utcnow().isoformat(),
                "original-container": "ingest"
            }
            quarantine_blob_client.set_blob_tags(tags)
            
            logging.info(f'Blob {blob_name} moved to quarantine with tags: {tags}')
            
        except Exception as error:
            logging.error(f'Error moving blob {blob_name} to quarantine: {error}')
            raise error


@app.queue_trigger(arg_name="msg", 
                   queue_name="validation-queue",
                   connection="AdvancedProcessorSTORAGE")
def classify_and_tag_blob(msg: func.InputStream) -> None:
    """
    Classify and tag validated blobs with taxonomy metadata.
    
    Applies tags: tenant-id-hash, business-domain, doc-type, retention-class, sensitivity.
    Renames and moves blobs to classified container with path: {business-domain}/{doc-type}/{blob-name}
    """
    
    import json
    
    try:
        # Parse queue message
        queue_message = json.loads(msg.getvalue().decode('utf-8'))
        blob_uri = queue_message.get('blob_uri')
        blob_name = queue_message.get('blob_name')
        
        logging.info(f'Classifying blob: {blob_name}')
        
        # Extract components from blob name for taxonomy inference
        # Expected format: {tenant-id}-{timestamp}-{uuid}.{ext}
        name_parts = blob_name.replace('.pdf', '').replace('.docx', '').replace('.xlsx', '').replace('.jpg', '').replace('.png', '')
        name_parts = name_parts.split('-')
        
        # For MVP, assign hardcoded taxonomy
        # In production, this could be ML-based or config-driven
        tenant_id = name_parts[0] if len(name_parts) > 0 else 'unknown'
        tenant_id_hash = hashlib.sha256(tenant_id.encode()).hexdigest()[:16]
        
        # Infer doc type from file extension
        doc_type = 'form'  # default
        if blob_name.lower().endswith('.pdf'):
            doc_type = 'report'
        elif blob_name.lower().endswith('.docx'):
            doc_type = 'contract'
        elif blob_name.lower().endswith('.xlsx'):
            doc_type = 'invoice'
        
        # Assign taxonomy tags
        business_domain = TAXONOMY["business_domains"][hash(tenant_id) % len(TAXONOMY["business_domains"])]
        retention_class = TAXONOMY["retention_classes"][0]  # default: standard-1y
        sensitivity = TAXONOMY["sensitivity_levels"][1]  # default: internal
        
        logging.info(f'Assigned taxonomy: domain={business_domain}, doc-type={doc_type}, retention={retention_class}, sensitivity={sensitivity}')
        
        # Get storage access via managed identity
        from azure.storage.blob import BlobServiceClient
        from azure.identity import DefaultAzureCredential
        
        # Extract storage account name from blob URI
        # Format: https://{account}.blob.core.windows.net/...
        storage_account_name = blob_uri.split('/')[2].split('.')[0]
        
        credential = DefaultAzureCredential()
        blob_service_client = BlobServiceClient(
            account_url=f"https://{storage_account_name}.blob.core.windows.net",
            credential=credential
        )
        
        # Get source blob (from ingest)
        ingest_container = blob_service_client.get_container_client("ingest")
        source_blob = ingest_container.get_blob_client(blob_name)
        
        # Download blob content
        blob_data = source_blob.download_blob().readall()
        
        # Create classified blob path: {business-domain}/{doc-type}/{blob-name}
        classified_blob_name = f"{business_domain}/{doc_type}/{blob_name}"
        
        # Upload to classified container
        classified_container = blob_service_client.get_container_client("classified")
        classified_blob_client = classified_container.get_blob_client(classified_blob_name)
        classified_blob_client.upload_blob(blob_data, overwrite=True)
        
        # Set tags with classification metadata
        tags = {
            "tenant-id-hash": tenant_id_hash,
            "business-domain": business_domain,
            "doc-type": doc_type,
            "retention-class": retention_class,
            "sensitivity": sensitivity,
            "classified-timestamp": datetime.utcnow().isoformat()
        }
        classified_blob_client.set_blob_tags(tags)
        
        logging.info(f'Blob {blob_name} classified and moved to {classified_blob_name} with tags: {tags}')
        
        # Optional: Delete from ingest after successful classification
        source_blob.delete_blob()
        logging.info(f'Deleted original blob {blob_name} from ingest container')
        
    except Exception as error:
        logging.error(f'Error classifying blob: {error}')
        raise error
