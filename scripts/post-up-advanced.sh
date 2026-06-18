#!/bin/bash

commands=("az")

for cmd in "${commands[@]}"; do
  if ! command -v "$cmd" &>/dev/null; then
    echo "Error: $cmd command is not available, check pre-requisites in README.md"
    exit 1
  fi
done

echo "Loading azd .env file from current environment..."

while IFS='=' read -r key value; do
    value=$(echo "$value" | sed 's/^"//' | sed 's/"$//')
    export "$key=$value"
done <<EOF
$(azd env get-values)
EOF

# Get the function blobs_extension key for advanced function app
blobs_extension=$(az functionapp keys list -n ${AZURE_ADVANCED_FUNCTION_APP_NAME} -g ${RESOURCE_GROUP} --query "systemKeys.blobs_extension" -o tsv)

# Create Event Grid subscription for validation function on ingest container
endpointUrl="https://${AZURE_ADVANCED_FUNCTION_APP_NAME}.azurewebsites.net/runtime/webhooks/blobs?functionName=Host.Functions.validate_and_quarantine_blob&code=${blobs_extension}"
filter="/blobServices/default/containers/${INGEST_CONTAINER_NAME}"

echo "Creating Event Grid subscription for validation function on ingest container..."
az eventgrid system-topic event-subscription create -n "ingest-validation-subscription" -g "${RESOURCE_GROUP}" --system-topic-name "${INGEST_SYSTEM_TOPIC_NAME}" --endpoint-type "webhook" --endpoint "$endpointUrl" --included-event-types "Microsoft.Storage.BlobCreated" --subject-begins-with "$filter"

echo "Event Grid subscriptions created successfully for advanced path."
echo ""
echo "Advanced deployment summary:"
echo "- Function App: ${AZURE_ADVANCED_FUNCTION_APP_NAME}"
echo "- Ingest Container: ${INGEST_CONTAINER_NAME}"
echo "- Quarantine Container: ${QUARANTINE_CONTAINER_NAME}"
echo "- Classified Container: ${CLASSIFIED_CONTAINER_NAME}"
echo "- Storage Account: ${AZURE_STORAGE_ACCOUNT_NAME}"
echo ""
echo "Workflow:"
echo "1. Upload files to ingest container"
echo "2. validate_and_quarantine_blob: validates files, moves invalid to quarantine"
echo "3. classify_and_tag_blob: classifies valid files, moves to classified with taxonomy tags"
