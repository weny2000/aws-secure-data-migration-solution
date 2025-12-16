# Design Document

## Overview

This design document specifies a hybrid cloud architecture for secure, load-aware database migration and synchronization between an on-premises data center and AWS. The system leverages AWS Database Migration Service (DMS) for data replication, with intelligent orchestration via AWS Step Functions that automatically controls replication based on source database load metrics. This ensures minimal impact on business operations during peak periods while maintaining continuous synchronization during low-load windows.

The architecture consists of five primary layers:
1. **Secure Connectivity Layer**: VPN tunnel for encrypted data transit
2. **Data Replication Layer**: DMS infrastructure for full load and CDC operations
3. **Monitoring Layer**: Custom metrics collection and CloudWatch integration
4. **Orchestration Layer**: Step Functions state machine with retry logic
5. **Control Layer**: Lambda-based DMS task management

## Architecture

### High-Level Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                     On-Premises Data Center                         │
│                                                                     │
│  ┌──────────────────┐         ┌─────────────────────┐            │
│  │ Source Database  │◄────────│ Monitoring Agent    │            │
│  │  (Production)    │         │ (Metrics Collector) │            │
│  └────────┬─────────┘         └──────────┬──────────┘            │
│           │                               │                        │
└───────────┼───────────────────────────────┼────────────────────────┘
            │                               │
            │ Encrypted VPN Tunnel          │ CloudWatch PutMetric
            │                               │
┌───────────▼───────────────────────────────▼────────────────────────┐
│                          AWS Cloud (VPC)                            │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │                    Private Subnet                            │  │
│  │                                                              │  │
│  │  ┌──────────────────────────────────────────────────────┐  │  │
│  │  │      DMS Replication Instance                        │  │  │
│  │  │  ┌────────────┐         ┌──────────────┐           │  │  │
│  │  │  │ Full Load  │────────►│ CDC Engine   │           │  │  │
│  │  │  └────────────┘         └──────────────┘           │  │  │
│  │  └──────────────────────────────────────────────────────┘  │  │
│  │                              │                               │  │
│  └──────────────────────────────┼───────────────────────────────┘  │
│                                 │                                   │
│                                 ▼                                   │
│                    ┌─────────────────────────┐                     │
│                    │   Target Database       │                     │
│                    │   (RDS/Aurora)          │                     │
│                    └─────────────────────────┘                     │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐ │
│  │                  Monitoring & Control                         │ │
│  │                                                               │ │
│  │  ┌──────────────┐    ┌─────────────────┐   ┌──────────────┐│ │
│  │  │ CloudWatch   │───►│HighLoad/LowLoad │──►│  SNS Topic   ││ │
│  │  │ Custom       │    │    Alarms       │   │              ││ │
│  │  │ Metrics      │    └─────────────────┘   └──────┬───────┘│ │
│  │  └──────────────┘                                  │        │ │
│  │                                                     ▼        │ │
│  │                                      ┌──────────────────────┐│ │
│  │                                      │  Step Functions      ││ │
│  │                                      │  State Machine       ││ │
│  │                                      │  ┌────────────────┐  ││ │
│  │                                      │  │ Retry Logic    │  ││ │
│  │                                      │  │ (3 attempts)   │  ││ │
│  │                                      │  └────────┬───────┘  ││ │
│  │                                      └───────────┼──────────┘│ │
│  │                                                  ▼           │ │
│  │                                      ┌──────────────────────┐│ │
│  │                                      │  DMS Controller      ││ │
│  │                                      │  Lambda Function     ││ │
│  │                                      │  (Start/Stop Tasks)  ││ │
│  │                                      └──────────────────────┘│ │
│  │                                                               │ │
│  │  ┌──────────────────────────────────────────────────────┐   │ │
│  │  │  Admin Alert SNS Topic (Failure Notifications)       │   │ │
│  │  └──────────────────────────────────────────────────────┘   │ │
│  └──────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
```

### Component Interaction Flow

**Normal Operation - High Load Detected:**
1. Monitoring Agent collects metrics → CloudWatch
2. Metrics exceed threshold → HighLoadAlarm triggers
3. HighLoadAlarm → SNS Topic → Step Functions State Machine
4. State Machine → DMS Controller Lambda (stop request)
5. Lambda → DMS API (stop_replication_task)
6. DMS Task pauses, reducing load on Source Database

**Normal Operation - Low Load Detected:**
1. Metrics fall below threshold → LowLoadAlarm triggers
2. LowLoadAlarm → SNS Topic → Step Functions State Machine
3. State Machine → DMS Controller Lambda (start request)
4. Lambda → DMS API (start_replication_task)
5. DMS Task resumes replication

**Failure Scenario:**
1. DMS Controller Lambda fails (e.g., resource state conflict)
2. State Machine catches error → Retry with backoff
3. After 3 failed attempts → Admin Notification state
4. Critical alert published to Admin Alert SNS Topic

## Components and Interfaces

### 1. VPN Connection

**Purpose**: Establish secure, encrypted connectivity between on-premises and AWS

**Components**:
- Customer Gateway (CGW): Represents on-premises VPN endpoint
- Virtual Private Gateway (VGW): AWS-side VPN endpoint attached to VPC
- VPN Connection: IPsec tunnels (typically 2 for redundancy)

**Configuration**:
- Encryption: AES-256
- Authentication: Pre-shared keys or certificate-based
- Routing: Static routes or BGP for dynamic routing

**Interfaces**:
- Input: On-premises public IP, VPC CIDR blocks
- Output: Encrypted tunnel for database traffic

### 2. DMS Replication Instance

**Purpose**: Execute data migration and CDC operations

**Specifications**:
- Instance Class: Sized based on workload (e.g., dms.t3.medium, dms.r5.large)
- Storage: Sufficient IOPS for transaction log processing
- Network: Deployed in private subnet with security group restrictions
- Multi-AZ: Optional for high availability

**Interfaces**:
- Source Endpoint: Connection to on-premises database via VPN
- Target Endpoint: Connection to RDS/Aurora database
- Control Plane: DMS API for task management

### 3. DMS Task

**Purpose**: Define and execute replication job

**Configuration**:
- Migration Type: Full Load + CDC
- Table Mappings: Selection rules for tables/schemas to replicate
- Task Settings: Batch size, commit rate, validation options
- CDC Settings: Start position, transaction log handling

**States**:
- `creating`, `ready`, `running`, `stopped`, `failed`, `deleting`

**Interfaces**:
- API Operations: `start_replication_task`, `stop_replication_task`, `describe_replication_tasks`

### 4. Monitoring Agent

**Purpose**: Collect and publish source database load metrics

**Implementation Options**:
- Python/Bash script with AWS CLI
- CloudWatch Agent with custom metrics plugin
- Database-specific monitoring tool integration

**Metrics Collected**:
- `ActiveConnections`: Current number of active database connections
- `CPUUtilization`: Database server CPU usage percentage
- `TransactionsPerSecond`: Transaction throughput (optional)

**Publishing**:
- Namespace: `Custom/OnPremDB`
- Frequency: Every 60 seconds (configurable)
- Dimensions: `DatabaseInstance`, `Environment`

**Interfaces**:
- Input: Database connection credentials, CloudWatch API credentials
- Output: CloudWatch PutMetricData API calls

### 5. CloudWatch Alarms

**Purpose**: Detect high and low load conditions

**HighLoadAlarm Configuration**:
- Metric: `Custom/OnPremDB/ActiveConnections`
- Threshold: 70% of maximum connections (configurable)
- Evaluation Periods: 2 consecutive periods
- Datapoints to Alarm: 2 out of 2
- Action: Publish to Control SNS Topic with payload `{"action": "stop"}`

**LowLoadAlarm Configuration**:
- Metric: `Custom/OnPremDB/ActiveConnections`
- Threshold: 30% of maximum connections (configurable)
- Evaluation Periods: 3 consecutive periods
- Datapoints to Alarm: 3 out of 3
- Action: Publish to Control SNS Topic with payload `{"action": "start"}`

**Interfaces**:
- Input: CloudWatch metrics
- Output: SNS message to trigger orchestration

### 6. Step Functions State Machine

**Purpose**: Orchestrate DMS control operations with retry logic

**State Machine Definition** (simplified):

```json
{
  "Comment": "DMS Task Control with Retry Logic",
  "StartAt": "InvokeDMSController",
  "States": {
    "InvokeDMSController": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:REGION:ACCOUNT:function:DMSController",
      "Retry": [
        {
          "ErrorEquals": ["ResourceInUseException", "InvalidResourceStateException"],
          "IntervalSeconds": 10,
          "MaxAttempts": 3,
          "BackoffRate": 2.0
        }
      ],
      "Catch": [
        {
          "ErrorEquals": ["States.ALL"],
          "Next": "NotifyAdmin"
        }
      ],
      "End": true
    },
    "NotifyAdmin": {
      "Type": "Task",
      "Resource": "arn:aws:states:::sns:publish",
      "Parameters": {
        "TopicArn": "arn:aws:sns:REGION:ACCOUNT:AdminAlert",
        "Message.$": "$.errorMessage",
        "Subject": "CRITICAL: DMS Control Operation Failed"
      },
      "End": true
    }
  }
}
```

**Retry Strategy**:
- Initial retry after 10 seconds
- Exponential backoff with rate 2.0 (10s, 20s, 40s)
- Maximum 3 retry attempts
- Catches transient DMS API errors

**Interfaces**:
- Input: SNS message with `{"action": "start"}` or `{"action": "stop"}`
- Output: Success/failure status, admin notification on failure

### 7. DMS Controller Lambda

**Purpose**: Execute DMS API operations based on orchestration commands

**Runtime**: Python 3.11 or Node.js 18.x

**Core Logic**:
```python
import boto3
import os

dms_client = boto3.client('dms')
TASK_ARN = os.environ['DMS_TASK_ARN']

def lambda_handler(event, context):
    action = event.get('action')  # 'start' or 'stop'
    
    # Check current task state for idempotency
    response = dms_client.describe_replication_tasks(
        Filters=[{'Name': 'replication-task-arn', 'Values': [TASK_ARN]}]
    )
    current_state = response['ReplicationTasks'][0]['Status']
    
    # Idempotent handling
    if action == 'start' and current_state == 'running':
        return {'status': 'already_running', 'message': 'Task is already running'}
    elif action == 'stop' and current_state == 'stopped':
        return {'status': 'already_stopped', 'message': 'Task is already stopped'}
    
    # Execute operation
    if action == 'start':
        dms_client.start_replication_task(
            ReplicationTaskArn=TASK_ARN,
            StartReplicationTaskType='resume-processing'
        )
        return {'status': 'started', 'message': 'Task started successfully'}
    elif action == 'stop':
        dms_client.stop_replication_task(ReplicationTaskArn=TASK_ARN)
        return {'status': 'stopped', 'message': 'Task stopped successfully'}
    else:
        raise ValueError(f'Invalid action: {action}')
```

**Environment Variables**:
- `DMS_TASK_ARN`: ARN of the DMS replication task to control

**IAM Permissions Required**:
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "dms:StartReplicationTask",
        "dms:StopReplicationTask",
        "dms:DescribeReplicationTasks"
      ],
      "Resource": "arn:aws:dms:REGION:ACCOUNT:task:TASK_ID"
    }
  ]
}
```

**Interfaces**:
- Input: Event with `action` field ('start' or 'stop')
- Output: Status object with operation result

### 8. SNS Topics

**Control SNS Topic**:
- Purpose: Trigger Step Functions from CloudWatch Alarms
- Subscribers: Step Functions State Machine
- Message Format: `{"action": "start"}` or `{"action": "stop"}`

**Admin Alert SNS Topic**:
- Purpose: Notify administrators of critical failures
- Subscribers: Email, SMS, PagerDuty, Slack webhooks
- Message Format: Detailed error context from Step Functions

## Data Models

### CloudWatch Metric Data Model

```json
{
  "Namespace": "Custom/OnPremDB",
  "MetricData": [
    {
      "MetricName": "ActiveConnections",
      "Value": 145,
      "Unit": "Count",
      "Timestamp": "2025-11-29T10:30:00Z",
      "Dimensions": [
        {"Name": "DatabaseInstance", "Value": "prod-db-01"},
        {"Name": "Environment", "Value": "production"}
      ]
    }
  ]
}
```

### DMS Task State Model

```json
{
  "ReplicationTaskIdentifier": "prod-migration-task",
  "ReplicationTaskArn": "arn:aws:dms:us-east-1:123456789012:task:ABCDEFG",
  "Status": "running",
  "ReplicationTaskStats": {
    "FullLoadProgressPercent": 100,
    "ElapsedTimeMillis": 3600000,
    "TablesLoaded": 50,
    "TablesLoading": 0,
    "TablesQueued": 0,
    "TablesErrored": 0
  },
  "ReplicationTaskSettings": {
    "TargetMetadata": {
      "SupportLobs": true,
      "FullLobMode": false,
      "LobChunkSize": 64
    },
    "FullLoadSettings": {
      "TargetTablePrepMode": "DROP_AND_CREATE",
      "MaxFullLoadSubTasks": 8
    },
    "ChangeProcessingTuning": {
      "BatchApplyEnabled": true,
      "BatchApplyTimeoutMin": 1,
      "BatchApplyTimeoutMax": 30
    }
  }
}
```

### Step Functions Execution Input

```json
{
  "action": "stop",
  "source": "CloudWatch-HighLoadAlarm",
  "timestamp": "2025-11-29T10:30:00Z",
  "alarmName": "OnPremDB-HighLoad",
  "metricValue": 152,
  "threshold": 140
}
```

### Admin Alert Message Model

```json
{
  "severity": "CRITICAL",
  "component": "DMS-Controller",
  "operation": "stop_replication_task",
  "taskArn": "arn:aws:dms:us-east-1:123456789012:task:ABCDEFG",
  "errorType": "InvalidResourceStateException",
  "errorMessage": "Task is in 'stopping' state and cannot be stopped",
  "retryAttempts": 3,
  "timestamp": "2025-11-29T10:35:00Z",
  "executionArn": "arn:aws:states:us-east-1:123456789012:execution:...",
  "recommendedAction": "Check DMS console for task state. Manual intervention may be required."
}
```

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*


### Property 1: Monitoring agent metric collection and publishing

*For any* execution of the monitoring agent, it should successfully collect database metrics (connection count, CPU load) and publish them to CloudWatch under the correct custom namespace with proper dimensions.

**Validates: Requirements 3.1, 3.2**

### Property 2: DMS Controller idempotent operation handling

*For any* DMS task in a given state (running or stopped), when the DMS Controller receives a control request that would transition the task to its current state (start on running, stop on stopped), the controller should acknowledge the request without error and maintain the current state.

**Validates: Requirements 8.1, 8.2**

### Property 3: Monitoring agent metric collection completeness

*For any* execution of the monitoring agent, it should successfully collect all required database metrics (connection count and CPU load) from the source database without missing any configured metric.

**Validates: Requirements 3.1**

### Property 4: Monitoring agent CloudWatch publishing correctness

*For any* set of collected metrics, when the monitoring agent publishes to CloudWatch, the metrics should be published under the correct custom namespace with all required dimensions (DatabaseInstance, Environment) properly set.

**Validates: Requirements 3.2**

### Property 5: Admin alert message completeness

*For any* DMS control operation failure that exhausts all retries, the generated admin alert message should contain all required troubleshooting fields: severity, component, operation, taskArn, errorType, errorMessage, retryAttempts, timestamp, executionArn, and recommendedAction.

**Validates: Requirements 5.2, 5.4**

### Property 6: Lambda error propagation for retry logic

*For any* transient DMS API error (ResourceInUseException, InvalidResourceStateException), the DMS Controller Lambda should propagate the error with proper error type classification so that the Step Functions retry logic can be triggered appropriately.

**Validates: Requirements 4.2**

## Error Handling

### Error Categories

**1. Transient Errors (Retriable)**
- `InvalidResourceStateException`: DMS task is in a transitional state (e.g., 'stopping', 'starting')
- `ResourceInUseException`: DMS resource is temporarily locked by another operation
- `ThrottlingException`: API rate limit exceeded

**Handling Strategy**: Automatic retry with exponential backoff via Step Functions (up to 3 attempts)

**2. Permanent Errors (Non-Retriable)**
- `ResourceNotFoundException`: DMS task ARN does not exist
- `AccessDeniedException`: IAM permissions insufficient
- `InvalidParameterException`: Invalid input to Lambda function

**Handling Strategy**: Immediate failure, publish to Admin Alert SNS Topic

**3. Network Errors**
- VPN tunnel disconnection
- DMS endpoint connectivity failure
- CloudWatch API unavailability

**Handling Strategy**:
- VPN: CloudWatch alarm triggers admin notification
- DMS endpoint: DMS service handles with built-in retry
- CloudWatch API: Monitoring agent implements local retry with backoff

### Error Handling Flow

```
┌─────────────────────────────────────────────────────────────┐
│                    Error Occurs                              │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
              ┌──────────────────────┐
              │  Classify Error Type  │
              └──────────┬───────────┘
                         │
         ┌───────────────┼───────────────┐
         │               │               │
         ▼               ▼               ▼
   ┌─────────┐    ┌──────────┐   ┌──────────┐
   │Transient│    │Permanent │   │ Network  │
   └────┬────┘    └─────┬────┘   └────┬─────┘
        │               │              │
        ▼               ▼              ▼
   ┌─────────┐    ┌──────────┐   ┌──────────┐
   │  Retry  │    │  Alert   │   │ Context  │
   │ Logic   │    │  Admin   │   │Specific  │
   │(3x max) │    │Immediate │   │ Handler  │
   └────┬────┘    └─────┬────┘   └────┬─────┘
        │               │              │
        │               └──────┬───────┘
        ▼                      ▼
   ┌─────────┐          ┌──────────┐
   │Success? │          │  Admin   │
   └────┬────┘          │  Alert   │
        │               └──────────┘
    No  │  Yes
        ▼
   ┌─────────┐
   │  Admin  │
   │  Alert  │
   └─────────┘
```

### Lambda Function Error Handling

```python
def lambda_handler(event, context):
    try:
        action = event.get('action')
        if not action or action not in ['start', 'stop']:
            raise ValueError(f'Invalid action: {action}')
        
        # Get current state
        response = dms_client.describe_replication_tasks(
            Filters=[{'Name': 'replication-task-arn', 'Values': [TASK_ARN]}]
        )
        
        if not response['ReplicationTasks']:
            raise ResourceNotFoundException(f'Task not found: {TASK_ARN}')
        
        current_state = response['ReplicationTasks'][0]['Status']
        
        # Idempotent handling
        if action == 'start' and current_state == 'running':
            return {
                'statusCode': 200,
                'status': 'already_running',
                'message': 'Task is already running'
            }
        elif action == 'stop' and current_state == 'stopped':
            return {
                'statusCode': 200,
                'status': 'already_stopped',
                'message': 'Task is already stopped'
            }
        
        # Execute operation
        if action == 'start':
            dms_client.start_replication_task(
                ReplicationTaskArn=TASK_ARN,
                StartReplicationTaskType='resume-processing'
            )
            return {'statusCode': 200, 'status': 'started'}
        else:
            dms_client.stop_replication_task(ReplicationTaskArn=TASK_ARN)
            return {'statusCode': 200, 'status': 'stopped'}
            
    except (InvalidResourceStateException, ResourceInUseException) as e:
        # Transient errors - propagate for Step Functions retry
        logger.warning(f'Transient error: {str(e)}')
        raise
    except (ResourceNotFoundException, AccessDeniedException) as e:
        # Permanent errors - log and raise for immediate admin notification
        logger.error(f'Permanent error: {str(e)}')
        raise
    except Exception as e:
        # Unexpected errors
        logger.error(f'Unexpected error: {str(e)}')
        raise
```

### Monitoring Agent Error Handling

```python
def collect_and_publish_metrics():
    max_retries = 3
    retry_delay = 5  # seconds
    
    for attempt in range(max_retries):
        try:
            # Collect metrics from database
            metrics = collect_database_metrics()
            
            # Publish to CloudWatch
            cloudwatch.put_metric_data(
                Namespace='Custom/OnPremDB',
                MetricData=metrics
            )
            
            logger.info('Metrics published successfully')
            return
            
        except DatabaseConnectionError as e:
            logger.error(f'Database connection failed (attempt {attempt + 1}): {e}')
            if attempt < max_retries - 1:
                time.sleep(retry_delay * (2 ** attempt))  # Exponential backoff
            else:
                # After all retries, log critical error
                logger.critical('Failed to collect metrics after all retries')
                # Optionally publish a metric indicating monitoring failure
                publish_monitoring_failure_metric()
                
        except ClientError as e:
            if e.response['Error']['Code'] == 'ThrottlingException':
                logger.warning(f'CloudWatch throttling (attempt {attempt + 1})')
                time.sleep(retry_delay * (2 ** attempt))
            else:
                logger.error(f'CloudWatch API error: {e}')
                raise
```

## Testing Strategy

### Overview

This system requires a dual testing approach combining unit tests for component-level validation and property-based tests for verifying universal correctness properties. The testing strategy focuses on the custom code components (Monitoring Agent, DMS Controller Lambda) while treating AWS managed services (DMS, Step Functions, CloudWatch) as external dependencies that can be mocked or stubbed.

### Unit Testing

**Monitoring Agent Unit Tests**:
- Test database connection and metric collection with mock database
- Test CloudWatch API calls with mocked boto3 client
- Test error handling for database connection failures
- Test retry logic with exponential backoff
- Test metric data structure formatting

**DMS Controller Lambda Unit Tests**:
- Test action parameter validation (valid/invalid actions)
- Test DMS API calls with mocked boto3 DMS client
- Test idempotent behavior with various task states
- Test error classification and propagation
- Test environment variable handling

**Test Framework**: pytest (Python) or Jest (Node.js)

**Mocking Strategy**: Use boto3 stubber or moto library for AWS service mocking

### Property-Based Testing

Property-based testing will verify that our code behaves correctly across a wide range of inputs and states, catching edge cases that example-based tests might miss.

**Property Testing Framework**: Hypothesis (Python) or fast-check (Node.js)

**Test Configuration**: Each property test should run a minimum of 100 iterations to ensure adequate coverage of the input space.

**Property Test Tagging**: Each property-based test must include a comment tag in this format:
```python
# Feature: aws-dms-load-aware-migration, Property 2: DMS Controller idempotent operation handling
```

### Property-Based Test Specifications

**Property Test 1: Monitoring Agent Metric Collection Completeness**
- **Property**: Feature: aws-dms-load-aware-migration, Property 3: Monitoring agent metric collection completeness
- **Generator**: Random database states (connection counts, CPU percentages)
- **Test**: For any database state, the monitoring agent should collect all configured metrics
- **Validation**: Verify that the returned metric set contains all required metric names
- **Validates**: Requirements 3.1

**Property Test 2: Monitoring Agent CloudWatch Publishing Correctness**
- **Property**: Feature: aws-dms-load-aware-migration, Property 4: Monitoring agent CloudWatch publishing correctness
- **Generator**: Random metric data with various values
- **Test**: For any collected metrics, verify CloudWatch publish call includes correct namespace and dimensions
- **Validation**: Assert namespace is 'Custom/OnPremDB' and dimensions include DatabaseInstance and Environment
- **Validates**: Requirements 3.2

**Property Test 3: DMS Controller Idempotent Operation Handling**
- **Property**: Feature: aws-dms-load-aware-migration, Property 2: DMS Controller idempotent operation handling
- **Generator**: Random combinations of (action, current_task_state) where action ∈ {start, stop} and state ∈ {running, stopped, starting, stopping}
- **Test**: For any task state, verify that redundant operations (start on running, stop on stopped) return success without error
- **Validation**: Assert statusCode is 200 and no exceptions are raised for idempotent cases
- **Validates**: Requirements 8.1, 8.2

**Property Test 4: Admin Alert Message Completeness**
- **Property**: Feature: aws-dms-load-aware-migration, Property 5: Admin alert message completeness
- **Generator**: Random error scenarios with various error types and contexts
- **Test**: For any error that triggers admin notification, verify the alert message contains all required fields
- **Validation**: Assert presence of: severity, component, operation, taskArn, errorType, errorMessage, retryAttempts, timestamp, executionArn, recommendedAction
- **Validates**: Requirements 5.2, 5.4

**Property Test 5: Lambda Error Propagation for Retry Logic**
- **Property**: Feature: aws-dms-load-aware-migration, Property 6: Lambda error propagation for retry logic
- **Generator**: Random transient error types (InvalidResourceStateException, ResourceInUseException)
- **Test**: For any transient error from DMS API, verify Lambda propagates the error without catching it
- **Validation**: Assert that the error is raised and not caught, allowing Step Functions to handle retry
- **Validates**: Requirements 4.2

### Integration Testing

**VPN Connectivity Test**:
- Verify DMS Replication Instance can reach on-premises database through VPN
- Test failover behavior when VPN tunnel goes down
- Validate that traffic does not route through public internet

**End-to-End Orchestration Test**:
- Simulate high load condition → verify DMS task stops
- Simulate low load condition → verify DMS task starts
- Simulate transient failure → verify retry logic executes
- Simulate permanent failure → verify admin alert is sent

**DMS Replication Validation**:
- Perform full load and verify row counts match
- Generate source database changes and verify CDC replication
- Measure replication lag under various load conditions

### Performance Testing

**Monitoring Agent Performance**:
- Verify metric collection completes within 5 seconds
- Test behavior under database high load (slow query responses)
- Validate CloudWatch API call rate stays within limits

**Lambda Cold Start**:
- Measure Lambda cold start time (should be < 3 seconds)
- Test Lambda performance under concurrent invocations
- Validate timeout settings are appropriate

### Security Testing

**IAM Permission Validation**:
- Verify Lambda can only perform allowed DMS operations
- Test that overly permissive policies are not in place
- Validate monitoring agent cannot access unauthorized CloudWatch namespaces

**Network Security**:
- Verify DMS Replication Instance cannot access public internet
- Test that security groups enforce least-privilege access
- Validate VPN encryption is properly configured

### Test Execution Strategy

1. **Development Phase**: Run unit tests and property tests on every code change
2. **Pre-Deployment**: Execute full integration test suite in staging environment
3. **Post-Deployment**: Run smoke tests to verify basic functionality
4. **Ongoing**: Schedule weekly end-to-end tests to catch configuration drift

### Test Coverage Goals

- Unit Test Coverage: Minimum 80% code coverage for Lambda and monitoring agent
- Property Test Coverage: All 6 correctness properties must have corresponding property tests
- Integration Test Coverage: All critical paths (start, stop, retry, alert) must be tested

## Deployment Considerations

### Infrastructure as Code

All infrastructure should be defined using Infrastructure as Code (IaC) tools:
- **Terraform** or **AWS CloudFormation** for AWS resources
- **Version Control**: Store IaC in Git repository
- **Environment Separation**: Separate configurations for dev, staging, production

### Deployment Sequence

1. **VPN Setup**: Establish VPN connection first
2. **Network Configuration**: Configure VPC, subnets, security groups, route tables
3. **DMS Infrastructure**: Create DMS Replication Instance, endpoints, task
4. **Monitoring Setup**: Deploy monitoring agent on-premises, configure CloudWatch alarms
5. **Orchestration**: Deploy Lambda function, Step Functions state machine, SNS topics
6. **Validation**: Run integration tests to verify end-to-end functionality

### Configuration Management

**Externalized Configuration**:
- DMS Task ARN: Environment variable in Lambda
- Alarm Thresholds: CloudWatch alarm parameters (adjustable without code changes)
- Monitoring Frequency: Configurable in monitoring agent
- Retry Parameters: Step Functions state machine definition

**Secrets Management**:
- Database credentials: AWS Secrets Manager
- VPN pre-shared keys: AWS Secrets Manager
- API keys: AWS Secrets Manager

### Monitoring and Observability

**CloudWatch Dashboards**:
- DMS replication metrics (lag, throughput, errors)
- Lambda invocation metrics (duration, errors, throttles)
- Custom metrics from monitoring agent
- VPN tunnel status

**CloudWatch Alarms**:
- High/Low load alarms (trigger orchestration)
- VPN tunnel down alarm
- DMS replication lag alarm
- Lambda error rate alarm
- Monitoring agent failure alarm

**Logging**:
- Lambda logs: CloudWatch Logs with structured JSON logging
- DMS logs: CloudWatch Logs (enabled in DMS task settings)
- Monitoring agent logs: Local logs with rotation, optionally shipped to CloudWatch
- Step Functions execution history: Built-in execution logs

### Cost Optimization

**DMS Instance Sizing**:
- Start with smaller instance (dms.t3.medium)
- Monitor CPU and memory utilization
- Scale up if replication lag increases
- Consider reserved instances for long-term migrations

**Data Transfer Costs**:
- VPN data transfer: Charged per GB
- DMS replication: No additional charge for data transfer within same region
- CloudWatch metrics: First 10 custom metrics free, then $0.30 per metric

**Lambda Costs**:
- Minimal cost due to infrequent invocations (only on alarm triggers)
- Use ARM architecture (Graviton2) for 20% cost savings

### Disaster Recovery

**Backup Strategy**:
- DMS Task Configuration: Export and store in version control
- State Machine Definition: Store in version control
- Lambda Code: Store in version control with versioning enabled

**Recovery Procedures**:
- VPN Failure: Automatic failover to secondary tunnel (if configured)
- DMS Instance Failure: Multi-AZ deployment for automatic failover
- Lambda Failure: Automatic retry by Step Functions
- Complete Region Failure: Document manual failover procedures to alternate region

### Maintenance Windows

**Planned Maintenance**:
- Schedule during low-load periods
- Communicate maintenance windows to stakeholders
- Test rollback procedures before applying changes

**Zero-Downtime Updates**:
- Lambda: Use versioning and aliases for blue-green deployments
- DMS Task: Cannot update running task; requires stop, modify, restart
- State Machine: Update definition without affecting running executions 