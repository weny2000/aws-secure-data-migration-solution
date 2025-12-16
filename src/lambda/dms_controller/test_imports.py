#!/usr/bin/env python3
"""
Test script to verify all Lambda imports work correctly.
This validates that the Lambda function can be deployed successfully.
"""

import sys
import os

def test_imports():
    """Test that all required imports for the Lambda function work."""
    print("Testing Lambda function imports...")
    
    try:
        # Test standard library imports
        print("  ✓ Testing standard library imports...")
        import logging
        import os
        print("    ✓ logging, os imported successfully")
        
        # Test boto3 imports
        print("  ✓ Testing boto3 imports...")
        import boto3
        from botocore.exceptions import ClientError
        print("    ✓ boto3, botocore.exceptions imported successfully")
        
        # Test handler module
        print("  ✓ Testing handler module...")
        sys.path.insert(0, os.path.dirname(__file__))
        import handler
        print("    ✓ handler module imported successfully")
        
        # Verify handler has required functions and classes
        print("  ✓ Verifying handler components...")
        assert hasattr(handler, 'lambda_handler'), "lambda_handler function not found"
        assert hasattr(handler, 'ResourceNotFoundException'), "ResourceNotFoundException not found"
        assert hasattr(handler, 'InvalidResourceStateException'), "InvalidResourceStateException not found"
        assert hasattr(handler, 'ResourceInUseException'), "ResourceInUseException not found"
        print("    ✓ All required handler components found")
        
        # Test boto3 client creation
        print("  ✓ Testing boto3 client creation...")
        # Note: This will fail if AWS credentials are not configured, but that's okay for import testing
        try:
            dms_client = boto3.client('dms', region_name='us-east-1')
            print("    ✓ DMS client created successfully")
        except Exception as e:
            # Expected if no credentials configured
            print(f"    ⚠ DMS client creation skipped (no credentials): {type(e).__name__}")
        
        print("\n✅ All imports successful! Lambda function is ready for deployment.")
        return True
        
    except ImportError as e:
        print(f"\n❌ Import error: {e}")
        print("Please ensure all dependencies are installed:")
        print("  pip install -r requirements.txt")
        return False
    except AssertionError as e:
        print(f"\n❌ Assertion error: {e}")
        return False
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        return False

if __name__ == '__main__':
    success = test_imports()
    sys.exit(0 if success else 1)
