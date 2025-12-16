# Admin Alert Message Generation
# This module generates properly formatted admin alert messages for Step Functions

from datetime import datetime
from typing import Dict, Any


def generate_admin_alert_message(
    component: str,
    operation: str,
    task_arn: str,
    error_type: str,
    error_message: str,
    retry_attempts: int,
    execution_arn: str,
    recommended_action: str = None
) -> Dict[str, Any]:
    """
    Generate a properly formatted admin alert message for Step Functions.
    
    This function ensures that all required fields are present in the alert message
    to facilitate troubleshooting and incident response.
    
    Args:
        component: The system component that failed (e.g., "DMS-Controller")
        operation: The operation that failed (e.g., "stop_replication_task")
        task_arn: The ARN of the DMS replication task
        error_type: The type of error that occurred
        error_message: Detailed error message
        retry_attempts: Number of retry attempts made
        execution_arn: The Step Functions execution ARN
        recommended_action: Recommended action for the administrator (optional)
        
    Returns:
        dict: Admin alert message with all required fields
    """
    # Generate timestamp in ISO 8601 format
    timestamp = datetime.utcnow().isoformat() + 'Z'
    
    # Default recommended action if not provided
    if recommended_action is None:
        recommended_action = "Check DMS console for task state. Manual intervention may be required."
    
    # Construct the alert message with all required fields
    alert_message = {
        "severity": "CRITICAL",
        "component": component,
        "operation": operation,
        "taskArn": task_arn,
        "errorType": error_type,
        "errorMessage": error_message,
        "retryAttempts": retry_attempts,
        "timestamp": timestamp,
        "executionArn": execution_arn,
        "recommendedAction": recommended_action
    }
    
    return alert_message
