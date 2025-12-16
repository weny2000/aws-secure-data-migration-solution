# Step Functions State Machine Configuration

## Overview

This directory contains the AWS Step Functions state machine definition for orchestrating DMS replication task control operations based on source database load.

## State Machine Definition

The `state_machine.json` file defines a state machine that:

1. **Invokes DMS Controller Lambda** - Executes start/stop operations on the DMS replication task
2. **Implements Retry Logic** - Automatically retries transient errors with exponential backoff
3. **Notifies Administrators** - Sends critical alerts when operations fail after all retries

## Parameterized Values

The state machine definition uses template variables that must be replaced during deployment:

### Required Parameters

- **`${DMSControllerLambdaArn}`** - ARN of the DMS Controller Lambda function
  - Format: `arn:aws:lambda:REGION:ACCOUNT_ID:function:DMSController`
  - Example: `arn:aws:lambda:us-east-1:123456789012:function:DMSController`

- **`${AdminAlertSNSTopicArn}`** - ARN of the Admin Alert SNS Topic
  - Format: `arn:aws:sns:REGION:ACCOUNT_ID:AdminAlert`
  - Example: `arn:aws:sns:us-east-1:123456789012:AdminAlert`

## Deployment

### Using Terraform

When deploying with Terraform, use the `templatefile` function to substitute parameters:

```hcl
resource "aws_sfn_state_machine" "dms_control" {
  name     = "dms-load-aware-control"
  role_arn = aws_iam_role.step_functions_role.arn

  definition = templatefile("${path.module}/../step_functions/state_machine.json", {
    DMSControllerLambdaArn  = aws_lambda_function.dms_controller.arn
    AdminAlertSNSTopicArn   = aws_sns_topic.admin_alert.arn
  })
}
```

### Using AWS CLI

Replace parameters manually and deploy:

```bash
# Replace parameters
sed -e "s|\${DMSControllerLambdaArn}|arn:aws:lambda:us-east-1:123456789012:function:DMSController|g" \
    -e "s|\${AdminAlertSNSTopicArn}|arn:aws:sns:us-east-1:123456789012:AdminAlert|g" \
    state_machine.json > state_machine_deployed.json

# Create state machine
aws stepfunctions create-state-machine \
  --name dms-load-aware-control \
  --definition file://state_machine_deployed.json \
  --role-arn arn:aws:iam::123456789012:role/StepFunctionsExecutionRole
```

### Using CloudFormation

```yaml
Resources:
  DMSControlStateMachine:
    Type: AWS::StepFunctions::StateMachine
    Properties:
      StateMachineName: dms-load-aware-control
      RoleArn: !GetAtt StepFunctionsExecutionRole.Arn
      DefinitionString: !Sub |
        {
          "Comment": "DMS Task Control with Retry Logic - Orchestrates DMS replication task start/stop operations based on source database load with automatic retry and admin notification on failure",
          "StartAt": "InvokeDMSController",
          "States": {
            "InvokeDMSController": {
              "Type": "Task",
              "Resource": "${DMSControllerLambda.Arn}",
              ...
            }
          }
        }
```

## Retry Configuration

The state machine implements the following retry logic for transient errors:

- **Error Types**: `InvalidResourceStateException`, `ResourceInUseException`
- **Initial Interval**: 10 seconds
- **Max Attempts**: 3
- **Backoff Rate**: 2.0 (exponential)
- **Retry Sequence**: 10s → 20s → 40s

### Total Retry Duration
- Minimum: 70 seconds (10 + 20 + 40)
- Maximum: 70 seconds + Lambda execution time per attempt

## Error Handling

### Transient Errors (Retriable)
- `InvalidResourceStateException` - DMS task is in transitional state
- `ResourceInUseException` - DMS resource temporarily locked

These errors trigger automatic retry with exponential backoff.

### Permanent Errors (Non-Retriable)
All other errors (including `ResourceNotFoundException`, `AccessDeniedException`) are caught after retry exhaustion and trigger admin notification.

## Admin Alert Message Format

When an operation fails after all retries, the following structured message is sent to the Admin Alert SNS Topic:

```json
{
  "severity": "CRITICAL",
  "component": "DMS-Controller",
  "operation": "start|stop",
  "source": "CloudWatch-HighLoadAlarm|CloudWatch-LowLoadAlarm",
  "alarmName": "OnPremDB-HighLoad|OnPremDB-LowLoad",
  "errorType": "InvalidResourceStateException",
  "errorMessage": "Detailed error message from Lambda",
  "timestamp": "2025-11-30T10:35:00Z",
  "executionArn": "arn:aws:states:...",
  "stateMachineArn": "arn:aws:states:...",
  "recommendedAction": "Check DMS console for task state and CloudWatch logs for detailed error information. Manual intervention may be required to resolve the issue."
}
```

## Input Format

The state machine expects input from CloudWatch alarms via SNS in the following format:

```json
{
  "action": "start|stop",
  "source": "CloudWatch-HighLoadAlarm|CloudWatch-LowLoadAlarm",
  "timestamp": "2025-11-30T10:30:00Z",
  "alarmName": "OnPremDB-HighLoad",
  "metricValue": 152,
  "threshold": 140
}
```

## IAM Permissions Required

The Step Functions execution role requires the following permissions:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "lambda:InvokeFunction",
      "Resource": "arn:aws:lambda:REGION:ACCOUNT:function:DMSController"
    },
    {
      "Effect": "Allow",
      "Action": "sns:Publish",
      "Resource": "arn:aws:sns:REGION:ACCOUNT:AdminAlert"
    }
  ]
}
```

## Testing

### Test Successful Operation

```bash
aws stepfunctions start-execution \
  --state-machine-arn arn:aws:states:us-east-1:123456789012:stateMachine:dms-load-aware-control \
  --input '{"action":"stop","source":"test","alarmName":"test-alarm"}'
```

### Test Retry Logic

Temporarily modify the Lambda function to throw `InvalidResourceStateException` to verify retry behavior.

### Test Admin Notification

Temporarily modify the Lambda function to throw a permanent error after retries to verify admin alert delivery.

## Monitoring

Monitor state machine executions in the AWS Console:
- **Execution History**: View all executions and their status
- **CloudWatch Metrics**: Track execution duration, success/failure rates
- **CloudWatch Logs**: Enable logging for detailed execution traces

## Troubleshooting

### State Machine Fails Immediately
- Verify Lambda ARN is correct and Lambda function exists
- Check Step Functions execution role has permission to invoke Lambda

### Retry Logic Not Working
- Verify error types match exactly: `InvalidResourceStateException`, `ResourceInUseException`
- Check Lambda function is raising errors correctly (not catching them)

### Admin Alerts Not Received
- Verify SNS Topic ARN is correct
- Check SNS Topic has valid subscriptions (email, SMS, etc.)
- Verify Step Functions execution role has permission to publish to SNS

## Requirements Validation

This state machine implementation satisfies the following requirements:

- **Requirement 4.2**: Retry logic with exponential backoff for transient errors
- **Requirement 4.3**: Maximum 3 retry attempts before failure
- **Requirement 4.4**: Exponential backoff delays between retries
- **Requirement 4.5**: Transition to admin notification after retry exhaustion
- **Requirement 5.1**: Critical alert publication to Admin Alert SNS Topic
