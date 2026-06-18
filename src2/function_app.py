import hashlib
import json
import logging
from datetime import datetime

import azure.functions as func
import azurefunctions.extensions.bindings.blob as blob
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient

app = func.FunctionApp()

# Hardcoded taxonomy for classification
TAXONOMY = {
    "business_domains": ["finance", "hr", "ops", "legal", "marketing"],
    "doc_types": ["invoice", "contract", "report", "memo", "form"],
    "retention_classes": ["temp-7d", "standard-1y", "archive-7y"],
    "sensitivity_levels": ["public", "internal", "confidential", "restricted"],
}

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".jpg", ".png"}
MIN_FILE_SIZE = 1024
MAX_FILE_SIZE = 100 * 1024 * 1024


def _blob_service_from_blob_url(blob_url: str) -> BlobServiceClient:
    account_name = blob_url.split('/')[2].split('.')[0]
    credential = DefaultAzureCredential()
    return BlobServiceClient(
        account_url=f"https://{account_name}.blob.core.windows.net",
        credential=credential,
    )


def _classify_doc_type(blob_name: str) -> str:
    lower = blob_name.lower()
    if lower.endswith('.pdf'):
        return 'report'
    if lower.endswith('.docx'):
        return 'contract'
    if lower.endswith('.xlsx'):
        return 'invoice'
    return 'form'


@app.blob_trigger(
    arg_name="source_blob_client",
    path="ingest/{name}",
    connection="AdvancedProcessorSTORAGE",
    source=func.BlobSource.EVENT_GRID,
)
@app.queue_output(
    arg_name="validation_queue",
    queue_name="validation-queue",
    connection="AdvancedProcessorSTORAGE",
)
def validate_and_quarantine_blob(
    source_blob_client: blob.BlobClient,
    validation_queue: func.Out[str],
) -> None:
    blob_props = source_blob_client.get_blob_properties()
    blob_name = blob_props.name
    file_size = blob_props.size

    reasons: list[str] = []
    lower = blob_name.lower()

    if not any(lower.endswith(ext) for ext in ALLOWED_EXTENSIONS):
        reasons.append("bad-extension")
    if file_size < MIN_FILE_SIZE:
        reasons.append("undersized")
    if file_size > MAX_FILE_SIZE:
        reasons.append("oversized")
    if not blob_name or len(blob_name) < 5:
        reasons.append("bad-naming")

    if reasons:
        logging.warning("Validation failed for %s: %s", blob_name, reasons)
        blob_service = _blob_service_from_blob_url(source_blob_client.url)
        ingest_container = blob_service.get_container_client("ingest")
        quarantine_container = blob_service.get_container_client("quarantine")

        payload = ingest_container.get_blob_client(blob_name).download_blob().readall()
        quarantine_blob = quarantine_container.get_blob_client(blob_name)
        quarantine_blob.upload_blob(payload, overwrite=True)
        quarantine_blob.set_blob_tags(
            {
                "quarantine-reason": ";".join(reasons),
                "quarantine-timestamp": datetime.utcnow().isoformat(),
                "original-container": "ingest",
            }
        )
        return

    logging.info("Validation passed for %s. Queueing for classification.", blob_name)
    validation_queue.set(
        json.dumps(
            {
                "blob_uri": source_blob_client.url,
                "blob_name": blob_name,
                "valid": True,
            }
        )
    )


@app.queue_trigger(
    arg_name="msg",
    queue_name="validation-queue",
    connection="AdvancedProcessorSTORAGE",
)
def classify_and_tag_blob(msg: func.QueueMessage) -> None:
    message = json.loads(msg.get_body().decode("utf-8"))
    blob_name = message.get("blob_name", "")
    blob_uri = message.get("blob_uri", "")

    if not blob_name or not blob_uri:
        logging.warning("Skipping malformed classification message: %s", message)
        return

    tenant_id = blob_name.split("-")[0] if "-" in blob_name else "unknown"
    tenant_id_hash = hashlib.sha256(tenant_id.encode()).hexdigest()[:16]
    doc_type = _classify_doc_type(blob_name)
    business_domain = TAXONOMY["business_domains"][hash(tenant_id) % len(TAXONOMY["business_domains"])]
    retention_class = TAXONOMY["retention_classes"][1]
    sensitivity = TAXONOMY["sensitivity_levels"][1]

    blob_service = _blob_service_from_blob_url(blob_uri)
    ingest_container = blob_service.get_container_client("ingest")
    classified_container = blob_service.get_container_client("classified")

    payload = ingest_container.get_blob_client(blob_name).download_blob().readall()
    classified_name = f"{business_domain}/{doc_type}/{blob_name}"
    classified_blob = classified_container.get_blob_client(classified_name)
    classified_blob.upload_blob(payload, overwrite=True)
    classified_blob.set_blob_tags(
        {
            "tenant-id-hash": tenant_id_hash,
            "business-domain": business_domain,
            "doc-type": doc_type,
            "retention-class": retention_class,
            "sensitivity": sensitivity,
            "classified-timestamp": datetime.utcnow().isoformat(),
        }
    )

    ingest_container.get_blob_client(blob_name).delete_blob()
    logging.info("Classified %s to %s", blob_name, classified_name)
