#!/bin/bash
# Lambda Deployment Package Script for Linux/Mac
# This script packages the Lambda function code with dependencies

set -e

OUTPUT_DIR="dist"
PACKAGE_NAME="dms_controller_lambda.zip"

echo "Starting Lambda deployment package creation..."

# Get the script directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
OUTPUT_PATH="${SCRIPT_DIR}/${OUTPUT_DIR}"

# Create output directory if it doesn't exist
if [ -d "$OUTPUT_PATH" ]; then
    echo "Cleaning existing output directory..."
    rm -rf "$OUTPUT_PATH"
fi
mkdir -p "$OUTPUT_PATH"

# Create a temporary directory for packaging
TEMP_DIR="${OUTPUT_PATH}/temp"
mkdir -p "$TEMP_DIR"

echo "Installing dependencies..."

# Install dependencies to temp directory
# Note: boto3 is included in Lambda runtime, but we install it for completeness
REQUIREMENTS_FILE="${SCRIPT_DIR}/requirements.txt"
if [ -f "$REQUIREMENTS_FILE" ]; then
    pip install -r "$REQUIREMENTS_FILE" -t "$TEMP_DIR" --quiet
else
    echo "Warning: requirements.txt not found, skipping dependency installation"
fi

echo "Copying Lambda function code..."

# Copy Lambda handler
cp "${SCRIPT_DIR}/handler.py" "$TEMP_DIR/"

echo "Creating deployment package..."

# Create ZIP file
ZIP_PATH="${OUTPUT_PATH}/${PACKAGE_NAME}"
cd "$TEMP_DIR"
zip -r -q "$ZIP_PATH" .
cd "$SCRIPT_DIR"

# Clean up temp directory
rm -rf "$TEMP_DIR"

# Get file size
FILE_SIZE=$(du -h "$ZIP_PATH" | cut -f1)

echo ""
echo "Deployment package created successfully!"
echo "Package location: $ZIP_PATH"
echo "Package size: $FILE_SIZE"

# Verify the package
echo ""
echo "Verifying package contents..."
echo "Package contains:"
unzip -l "$ZIP_PATH" | tail -n +4 | head -n -2 | awk '{print "  - " $4}'

# Check for handler.py
if unzip -l "$ZIP_PATH" | grep -q "handler.py"; then
    echo ""
    echo "✓ handler.py found in package"
else
    echo ""
    echo "✗ ERROR: handler.py not found in package!"
    exit 1
fi

echo ""
echo "Deployment package is ready for upload to AWS Lambda"
echo "You can deploy this using:"
echo "  aws lambda update-function-code --function-name <function-name> --zip-file fileb://$ZIP_PATH"
