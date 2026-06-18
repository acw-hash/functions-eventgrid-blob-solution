$tools = @("az", "azd")

foreach ($tool in $tools) {
  if (!(Get-Command $tool -ErrorAction SilentlyContinue)) {
    Write-Host "Error: $tool command line tool is not available, check pre-requisites in README.md"
    exit 1
  }
}

Write-Host "Loading azd .env file from current environment"
foreach ($line in (& azd env get-values)) {
    if ($line -match "([^=]+)=(.*)") {
        $key = $matches[1]
        $value = $matches[2] -replace '^"|"$'
        [Environment]::SetEnvironmentVariable($key, $value)
    }
}

# Get the function blobs_extension key for validation function
$blobs_extension=$(az functionapp keys list -n ${env:AZURE_ADVANCED_FUNCTION_APP_NAME} -g ${env:RESOURCE_GROUP} --query "systemKeys.blobs_extension" -o tsv)

# Create Event Grid subscription for validation function on ingest container
# This triggers validate_and_quarantine_blob function
$endpointUrl="""https://" + ${env:AZURE_ADVANCED_FUNCTION_APP_NAME} + ".azurewebsites.net/runtime/webhooks/blobs?functionName=Host.Functions.validate_and_quarantine_blob&code=" + $blobs_extension + """"

$filter="/blobServices/default/containers/" + ${env:INGEST_CONTAINER_NAME}

Write-Host "Creating Event Grid subscription for validation function on ingest container..."
az eventgrid system-topic event-subscription create -n ingest-validation-subscription -g ${env:RESOURCE_GROUP} --system-topic-name ${env:INGEST_SYSTEM_TOPIC_NAME} --endpoint-type webhook --endpoint $endpointUrl --included-event-types Microsoft.Storage.BlobCreated --subject-begins-with $filter

Write-Output "Event Grid subscriptions created successfully for advanced path."
Write-Output ""
Write-Output "Advanced deployment summary:"
Write-Output "- Function App: ${env:AZURE_ADVANCED_FUNCTION_APP_NAME}"
Write-Output "- Ingest Container: ${env:INGEST_CONTAINER_NAME}"
Write-Output "- Quarantine Container: ${env:QUARANTINE_CONTAINER_NAME}"
Write-Output "- Classified Container: ${env:CLASSIFIED_CONTAINER_NAME}"
Write-Output "- Storage Account: ${env:AZURE_STORAGE_ACCOUNT_NAME}"
Write-Output ""
Write-Output "Workflow:"
Write-Output "1. Upload files to ingest container"
Write-Output "2. validate_and_quarantine_blob: validates files, moves invalid to quarantine"
Write-Output "3. classify_and_tag_blob: classifies valid files, moves to classified with taxonomy tags"
