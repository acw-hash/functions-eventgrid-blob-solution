<!--
---
name: Azure Functions Python Event Grid Blob Trigger using Azure Developer CLI
description: This template repository contains an Azure Functions reference sample using the Blob trigger with Event Grid source type, written in Python (v2 programming model) and deployed to Azure using the Azure Developer CLI (azd). The sample uses managed identity and a virtual network to make sure deployment is secure by default.
page_type: sample
products:
- azure
- azure-functions
- azure-blob-storage
- azure-virtual-network
- entra-id
urlFragment: functions-quickstart-python-azd-eventgrid-blob
languages:
- python
- bicep
- azdeveloper
---
-->

# Azure Functions Python Event Grid Blob Trigger using Azure Developer CLI

This template repository contains an Azure Functions reference sample using the Blob trigger with Event Grid source type, written in Python (v2 programming model) and deployed to Azure using the Azure Developer CLI (`azd`). When deployed to Azure the sample uses managed identity and a virtual network to make sure deployment is secure by default. You can control whether a VNet is used to secure storage in the sample by setting `VNET_ENABLED` to true or false in the AZD parameters.

This sample implements a simple function that copies PDF files from an `unprocessed-pdf` container to a `processed-pdf` container when new blobs are created using Azure SDK types. This straightforward example showcases how to use the Event Grid blob trigger to automatically respond to blob creation events in near real-time.

![Architecture diagram for Azure Functions Event Grid Blob Trigger](./img/architecture.png)

## Benefits of Event Grid Blob Trigger

This sample uses the Event Grid source type for the Blob trigger, which provides significant advantages over the traditional scan-based approach:

- **Near real-time processing**: Event Grid delivers blob events within milliseconds, eliminating polling delays
- **Cost efficient**: Reduces storage transaction costs from container scanning
- **Highly scalable**: Essential for Flex Consumption plans where polling-based triggers aren't available
- **Reliable**: Robust retry mechanism ensures events aren't missed during function downtime

The Event Grid approach is recommended for all new Blob trigger implementations, especially when using Flex Consumption plans where the traditional storage polling method isn't available.

## Two Deployment Paths: Simple and Advanced

This template supports **two distinct deployment modes**, each optimized for different use cases:

### Path 1: Simple (Default)
**Best for**: Straightforward document processing pipelines

- **Single Function**: `process_blob_upload` 
- **Trigger**: Event Grid on blob creation in `unprocessed-pdf` container
- **Behavior**: Copies PDFs from `unprocessed-pdf` → `processed-pdf`
- **Use case**: Basic document workflows, proof-of-concepts, demos
- **Command**: 
  ```bash
  azd env new simple
  azd env set VNET_ENABLED false
  azd up
  ```

### Path 2: Advanced
**Best for**: Enterprise-grade validation, compliance, and data classification

- **Two Functions**:
  1. **`validate_and_quarantine_blob`**: Validates file type, size, naming policy, and metadata
     - ✅ Valid files → queued for classification
     - ❌ Invalid files → moved to `quarantine` with reason codes (as blob tags)
  2. **`classify_and_tag_blob`**: Applies data classification taxonomy
     - Applies tags: `tenant-id-hash`, `business-domain`, `doc-type`, `retention-class`, `sensitivity`
     - Moves files to `classified/{business-domain}/{doc-type}/` with taxonomy tags
- **SFTP Access**: Enabled on storage account for direct document ingestion
- **Containers**: 
  - `ingest` - incoming documents (upload via API or SFTP)
  - `quarantine` - invalid documents with rejection reasons in tags
  - `classified` - processed documents with taxonom metadata
- **Use case**: Financial services, healthcare, legal, any compliance-heavy workflows
- **Command**:
  ```bash
  azd env new advanced
  azd env set VNET_ENABLED false
  azd up
  ```

Both paths support optional VNet isolation by setting `VNET_ENABLED=true` before deployment.

## Prerequisites

- [Azure Developer CLI](https://learn.microsoft.com/en-us/azure/developer/azure-developer-cli/install-azd)
- [Python 3.12+](https://www.python.org/downloads/)
- [Azure Functions Core Tools](https://learn.microsoft.com/azure/azure-functions/functions-run-local?pivots=programming-language-python#install-the-azure-functions-core-tools)
- To use Visual Studio Code to run and debug locally:
  - [Visual Studio Code](https://code.visualstudio.com/)
  - [Azure Storage extension](https://marketplace.visualstudio.com/items?itemName=ms-azuretools.vscode-azurestorage)
  - [Azure Functions extension](https://marketplace.visualstudio.com/items?itemName=ms-azuretools.vscode-azurefunctions)
  - [Python extension](https://marketplace.visualstudio.com/items?itemName=ms-python.python)
  - [REST Client](https://marketplace.visualstudio.com/items?itemName=humao.rest-client)
- [Azurite](https://learn.microsoft.com/en-us/azure/storage/common/storage-use-azurite) to emulate Azure Storage services when running locally

Optional for uploading blobs:

- [Azure CLI](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli) or
- [Azure Storage Explorer](https://azure.microsoft.com/en-us/products/storage/storage-explorer/#Download-4)

## Initialize the local project

To initialize a project from this `azd` template, clone the GitHub template repository locally using the `git clone` command:

    ```bash
    git clone https://github.com/Azure-Samples/functions-quickstart-python-azd-eventgrid-blob.git
    cd functions-quickstart-python-azd-eventgrid-blob
    ```

    You can also clone the repository from your own fork in GitHub.

## Start and prepare the local storage emulator

Azure Functions uses Azurite to emulate Azure Storage services when running locally. If you haven't done so, [install Azurite](https://learn.microsoft.com/en-us/azure/storage/common/storage-use-azurite#install-azurite).

Create two containers in the local storage emulator called `processed-pdf` and `unprocessed-pdf`. Follow these steps:

1. Ensure Azurite is running. For more details see [Run Azurite](https://learn.microsoft.com/en-us/azure/storage/common/storage-use-azurite#run-azurite)

2. Use Azure Storage Explorer, or the VS Code Storage Extension to create the containers.

3. Upload the PDF files from the `data` folder to the `unprocessed-pdf` container.

## Run your app

  **Using the terminal**

  - Navigate to the `src` directory:

    ```bash
    cd src
    ```

  - Create and activate a Python virtual environment:

    ```bash
    python -m venv .venv
    source .venv/bin/activate  # On Windows: .venv\Scripts\activate
    ```

  - Install dependencies:

    ```bash
    pip install -r requirements.txt
    ```

  - Start the Functions host locally:

    ```bash
    func start
    ```

  **Using Visual Studio Code**

- Open the project folder in a new terminal.
- Run the `code .` command to open the project in Visual Studio Code.
- Create and activate a Python virtual environment:
  - Open Command Palette (F1) and run `Python: Create Environment`
  - Select `Venv` and choose your Python 3.12+ interpreter
  - Select the `src/requirements.txt` file to install dependencies
- In the command palette (F1), type `Azurite: Start`, which enables debugging without warnings.
- Open the `src` folder in VS Code and press **F5** to run in the debugger. Make a note of the `localhost` URL endpoints, including the port, which might not be `7071`.

## Trigger the function

Now that the storage emulator is running, has files on the `unprocessed-pdf` container, and our app is running, we can execute the `process_blob_upload` function to simulate a new blob event.

- If you are using VS Code, Visual Studio, or other tooling that supports .http files, you can open the [`test.http`](./test.http) project file, update the port in the `@host` variable (if needed), and then click on Send Request to call the locally running `process_blob_upload` function. This will trigger the function to process the `PerksPlus.pdf` file by default. You can update the `@blobName` variable to process other PDF files from the data folder.

The `test.http` file uses REST Client variable syntax to make testing easier:

- `@host`: The base URL for your locally running function (default: `http://localhost:7071`)
- `@functionName`: The name of the function to trigger (`process_blob_upload`)
- `@blobContainer`: The source blob container (`unprocessed-pdf`)
- `@blobName`: The specific blob file to process (default: `PerksPlus.pdf`)

Make sure the file specified in `@blobName` exists in the `unprocessed-pdf` container before triggering the function.

## Source Code

The function code for the `process_blob_upload` endpoint is defined in [`function_app.py`](./src/function_app.py). The function uses the Python v2 programming model and the `@app.blob_trigger()` decorator to register the blob trigger with Event Grid source. The trigger provides a BlobClient of the file being processed. The function declaration also defines an input binding that gets a reference to the destination container where the files being processed will be uploaded.

    ```python
        @app.blob_trigger(arg_name="input_blob", 
                          path="unprocessed-pdf/{name}",
                          connection="PDFProcessorSTORAGE",
                          source=func.BlobSource.EVENT_GRID)
        @app.blob_input(arg_name="processed_container",
                        path="processed-pdf",
                        connection="PDFProcessorSTORAGE")
        def process_blob_upload(source_blob_client: blob.BlobClient, processed_container: blob.ContainerClient) -> None:
            blob_name = source_blob_client.get_blob_properties().name
            file_size = source_blob_client.get_blob_properties().size

            logging.info(f'Python Blob Trigger (using Event Grid) processed blob\n Name: {blob_name} \n Size: {file_size} bytes')

            # Copy the blob to the processed container with a new name
            processed_blob_name = f"processed-{blob_name}"
            if processed_container.get_blob_client(processed_blob_name).exists():
                logging.info(f'Blob {processed_blob_name} already exists in the processed container. Skipping upload.')
                return

            # Here you can add any processing logic for the input blob before uploading it to the processed container.

            # Upload the blob to the processed container using streams. You could add processing of the input stream logic here if needed.
            processed_container.upload_blob(processed_blob_name, source_blob_client.download_blob())
            logging.info(f'PDF processing complete for {blob_name}. Blob copied to processed container with new name {processed_blob_name}.')
    ```

## Verify that the files were copied

Now that you have triggered the function, use the Azure Storage Explorer, or the VS Code Storage Extension, to check that the `processed-pdf` container has the processed file in the local storage emulator.

## Deploy to Azure

Login to the Azure Developer CLI if you haven't already:

```bash
azd auth login
```

Choose your deployment path by creating an environment:

### Simple Path (Recommended for getting started)

```bash
azd env new simple
azd env set VNET_ENABLED false
azd up
```

### Advanced Path (Recommended for production/compliance)

```bash
azd env new advanced
azd env set VNET_ENABLED false
azd up
```

### With Virtual Network (Secure)

You can enable VNet for either path:

```bash
# Simple + VNet
azd env new simple-vnet
azd env set VNET_ENABLED true
azd up

# Advanced + VNet
azd env new advanced-vnet
azd env set VNET_ENABLED true
azd up
```

The first time you run `azd up` you will be prompted to supply these required deployment parameters:

| Parameter | Description |
| ---- | ---- |
| _Environment name_ | An environment that's used to maintain a unique deployment context for your app. You won't be prompted if you created the local project using `azd init`.|
| _Azure subscription_ | Azure subscription in which your resources are created.|
| _Azure location_ | Azure region in which to create the resource group that contains the new Azure resources. You can double check what regions support Flex Consumption [using the AZ CLI](https://learn.microsoft.com/cli/azure/functionapp?view=azure-cli-latest#az-functionapp-list-flexconsumption-locations).|

This `azd up` command will perform the following steps for you:

- Provision a new resource group and all resources needed for your chosen path
- Deploy the function app code to the function app
- Run the appropriate post-deployment script to configure Event Grid subscriptions

## Test on Azure

To test your deployed function, upload files to your chosen container and verify they are processed correctly.

### Simple Path Testing

Upload PDF files to the `unprocessed-pdf` container and verify they are automatically processed and copied to the `processed-pdf` container.

### Advanced Path Testing

#### Upload via SFTP

The advanced path enables SFTP on your storage account. You can upload files directly:

```bash
# Get your SFTP credentials from deployment output or Azure Portal
# Storage Account → Security + networking → SFTP

# Example: Connect with SFTP client
sftp sftp-user-{token}@yourstorageaccount.blob.core.windows.net:22
cd /ingest
put myfile.pdf
```

#### Upload via Azure CLI

```bash
# Upload a test file to the ingest container
STORAGE_ACCOUNT=$(azd env get-values | grep "AZURE_STORAGE_ACCOUNT_NAME" | cut -d'=' -f2 | tr -d '"')
az storage blob upload --account-name $STORAGE_ACCOUNT --container-name ingest --name test-file.pdf --file ./data/Benefit_Options.pdf --auth-mode login
```

#### Verify Processing

1. **Monitor validation function**:
   - In Azure Portal, go to your advanced Function App
   - Check the **Invocations** for `validate_and_quarantine_blob`
   - Monitor logs to see validation results

2. **Check quarantine for invalid files**:
   - Navigate to `quarantine` container in your storage account
   - View blob tags to see rejection reasons:
     - `quarantine-reason: bad-extension`
     - `quarantine-reason: oversized`
     - `quarantine-reason: bad-naming`

3. **Check classified container for valid files**:
   - Navigate to `classified` container
   - Verify files are organized by `{business-domain}/{doc-type}/`
   - View blob tags to see applied taxonomy:
     - `tenant-id-hash`: Privacy-safe hash of tenant
     - `business-domain`: finance, hr, ops, legal, marketing
     - `doc-type`: invoice, contract, report, memo, form
     - `retention-class`: temp-7d, standard-1y, archive-7y
     - `sensitivity`: public, internal, confidential, restricted

### Configure Storage Access (VNet Deployment Only)

If you deployed with VNet enabled (the default), you'll need to add your local IP address to the storage account firewall before you can upload files:

1. Get your public IP address by visiting [whatismyipaddress.com](https://whatismyipaddress.com/) or running:

  ```bash
  curl ifconfig.me
  ```

2. Configure the storage account network access settings using Azure CLI:

  ```bash
  # Get the storage account name from your deployment
  STORAGE_ACCOUNT=$(azd env get-values | grep "AZURE_STORAGE_ACCOUNT_NAME" | cut -d'=' -f2 | tr -d '"')
  
  # Enable public network access and set to selected networks
  az storage account update --name $STORAGE_ACCOUNT --public-network-access Enabled --default-action Deny
  
  # Add your IP to the firewall (replace YOUR_IP with your actual IP)
  az storage account network-rule add --account-name $STORAGE_ACCOUNT --ip-address YOUR_IP
  ```

  Alternatively, you can configure this through the Azure portal:

- Navigate to your storage account
- Go to **Security + networking** > **Networking**
- Set **Public network access** to **Enabled** and **Public network access scope** to **Enable from selected networks**
- Add your local IP address to the **IPv4 Addresses** allowed list

### Upload Test Files

1. **Using Azure CLI:**

  ```bash
  # Upload a test PDF file to the unprocessed-pdf container
  STORAGE_ACCOUNT=$(azd env get-values | grep "AZURE_STORAGE_ACCOUNT_NAME" | cut -d'=' -f2 | tr -d '"')
  az storage blob upload --account-name $STORAGE_ACCOUNT --container-name unprocessed-pdf --name test.pdf --file ./data/Benefit_Options.pdf --auth-mode login
  ```

2. **Using Azure Storage Explorer:**

- Connect to your Azure storage account
- Navigate to the `unprocessed-pdf` container
- Upload PDF files from the `data` folder

3. **Using Azure Portal:**

- Go to your storage account in the Azure portal
- Select **Containers** > **unprocessed-pdf**
- Click **Upload** and select PDF files to upload

### Verify Processing

After uploading files, check that they were processed:

1. **Monitor function execution:**

- In the Azure portal, go to your Function App
- In the **Overview** page click on **Invocations and more** for the **process_blob_upload** function
- You should see invocation logs showing the blob processing. Note this could take a few minutes to reflect.

2. **Check processed files:**

- Navigate to the `processed-pdf` container in your storage account
- Verify that files appear with the `processed-` prefix
- For example, `test.pdf` should become `processed-test.pdf`

The Event Grid blob trigger should process files within seconds of upload, demonstrating the near real-time capabilities of this approach.

## Redeploy your code

You can run the `azd up` command as many times as you need to both provision your Azure resources and deploy code updates to your function app.

>[!NOTE]
>Deployed code files are always overwritten by the latest deployment package.

## Clean up resources

When you're done working with your function app and related resources, you can use this command to delete the function app and its related resources from Azure and avoid incurring any further costs:

```bash
azd down
```

## Project Structure

```
functions-quickstart-python-azd-eventgrid-blob/
├── src/                          # Simple path function app
│   ├── function_app.py           # Single processor: process_blob_upload
│   ├── requirements.txt
│   └── host.json
├── src2/                         # Advanced path function app (NEW)
│   ├── function_app_advanced.py  # Two functions: validate + classify
│   ├── requirements.txt
│   └── host.json
├── infra/
│   ├── main.bicep                # Orchestrator (supports both paths)
│   ├── main.parameters.json      # Parameters (includes DEPLOYMENT_MODE)
│   ├── abbreviations.json
│   └── app/
│       ├── processor.bicep       # Function app module (shared)
│       ├── rbac.bicep            # Role assignments
│       ├── vnet.bicep            # Virtual network
│       └── storage-PrivateEndpoint.bicep
├── scripts/
│   ├── post-up-simple.ps1        # Simple path: Event Grid setup (Windows)
│   ├── post-up-simple.sh         # Simple path: Event Grid setup (POSIX)
│   ├── post-up-advanced.ps1      # Advanced path: Event Grid + SFTP (Windows)
│   ├── post-up-advanced.sh       # Advanced path: Event Grid + SFTP (POSIX)
│   ├── post-up-router.ps1        # Router: chooses simple or advanced (Windows)
│   └── post-up-router.sh         # Router: chooses simple or advanced (POSIX)
├── azure.yaml                    # AZD config (dual services)
├── .env.simple.template          # Simple path environment template
├── .env.advanced.template        # Advanced path environment template
└── data/                         # Sample PDF files
```

## Environment Variables

### Setting Deployment Path

```bash
# Choose deployment path
azd env set DEPLOYMENT_MODE simple       # Path 1
azd env set DEPLOYMENT_MODE advanced     # Path 2

# Optional: Control virtual network
azd env set VNET_ENABLED true            # Enable VNet (both paths)
azd env set VNET_ENABLED false           # Disable VNet (both paths, default)
```

### Deployment Outputs

After `azd up`, both paths output these to your environment:
- `AZURE_STORAGE_ACCOUNT_NAME` - Storage account name
- `AZURE_FUNCTION_APP_NAME` - Simple path function app (or main app)
- `DEPLOYMENT_MODE` - Which path was deployed
- `RESOURCE_GROUP` - Resource group name

**Advanced path only outputs:**
- `AZURE_ADVANCED_FUNCTION_APP_NAME` - Advanced function app
- `INGEST_CONTAINER_NAME` - Upload target for advanced path
- `QUARANTINE_CONTAINER_NAME` - Invalid files go here
- `CLASSIFIED_CONTAINER_NAME` - Valid classified files
- `INGEST_SYSTEM_TOPIC_NAME` - Event Grid topic for advanced path


