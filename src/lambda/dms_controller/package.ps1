# Lambda Deployment Package Script for Windows PowerShell
# This script packages the Lambda function code with dependencies

param(
    [string]$OutputDir = "dist",
    [string]$PackageName = "dms_controller_lambda.zip"
)

Write-Host "Starting Lambda deployment package creation..." -ForegroundColor Green

# Set error action preference
$ErrorActionPreference = "Stop"

# Get the script directory
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $ScriptDir))

# Create output directory if it doesn't exist
$OutputPath = Join-Path $ScriptDir $OutputDir
if (Test-Path $OutputPath) {
    Write-Host "Cleaning existing output directory..." -ForegroundColor Yellow
    Remove-Item -Path $OutputPath -Recurse -Force
}
New-Item -ItemType Directory -Path $OutputPath | Out-Null

# Create a temporary directory for packaging
$TempDir = Join-Path $OutputPath "temp"
New-Item -ItemType Directory -Path $TempDir | Out-Null

Write-Host "Installing dependencies..." -ForegroundColor Cyan

# Install dependencies to temp directory
# Note: boto3 is included in Lambda runtime, but we install it for completeness
$RequirementsFile = Join-Path $ScriptDir "requirements.txt"
if (Test-Path $RequirementsFile) {
    pip install -r $RequirementsFile -t $TempDir --quiet
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Error: Failed to install dependencies" -ForegroundColor Red
        exit 1
    }
} else {
    Write-Host "Warning: requirements.txt not found, skipping dependency installation" -ForegroundColor Yellow
}

Write-Host "Copying Lambda function code..." -ForegroundColor Cyan

# Copy Lambda handler
$HandlerFile = Join-Path $ScriptDir "handler.py"
Copy-Item -Path $HandlerFile -Destination $TempDir

Write-Host "Creating deployment package..." -ForegroundColor Cyan

# Create ZIP file
$ZipPath = Join-Path $OutputPath $PackageName
if (Test-Path $ZipPath) {
    Remove-Item -Path $ZipPath -Force
}

# Use PowerShell's Compress-Archive
Compress-Archive -Path "$TempDir\*" -DestinationPath $ZipPath -CompressionLevel Optimal

# Clean up temp directory
Remove-Item -Path $TempDir -Recurse -Force

# Get file size
$FileSize = (Get-Item $ZipPath).Length
$FileSizeMB = [math]::Round($FileSize / 1MB, 2)

Write-Host "`nDeployment package created successfully!" -ForegroundColor Green
Write-Host "Package location: $ZipPath" -ForegroundColor Cyan
Write-Host "Package size: $FileSizeMB MB" -ForegroundColor Cyan

# Verify the package
Write-Host "`nVerifying package contents..." -ForegroundColor Cyan
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [System.IO.Compression.ZipFile]::OpenRead($ZipPath)
$entries = $zip.Entries | Select-Object -ExpandProperty FullName
$zip.Dispose()

Write-Host "Package contains:" -ForegroundColor Cyan
$entries | ForEach-Object { Write-Host "  - $_" }

# Check for handler.py
if ($entries -contains "handler.py") {
    Write-Host "`n✓ handler.py found in package" -ForegroundColor Green
} else {
    Write-Host "`n✗ ERROR: handler.py not found in package!" -ForegroundColor Red
    exit 1
}

Write-Host "`nDeployment package is ready for upload to AWS Lambda" -ForegroundColor Green
Write-Host "You can deploy this using:" -ForegroundColor Cyan
Write-Host "  aws lambda update-function-code --function-name <function-name> --zip-file fileb://$ZipPath" -ForegroundColor Yellow
