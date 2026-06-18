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

Write-Host "Deployment mode: ${env:DEPLOYMENT_MODE}"

if (${env:DEPLOYMENT_MODE} -eq "advanced") {
  Write-Host "Routing to advanced post-deployment configuration..."
  & ./scripts/post-up-advanced.ps1
  if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
  }
} else {
  Write-Host "Routing to simple post-deployment configuration..."
  & ./scripts/post-up-simple.ps1
  if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
  }
}

Write-Host "Post-deployment script completed successfully."
