# Architecture Document

## Executive Summary

This document describes the architecture of a secure, load-aware database migration solution designed for small to medium-sized financial institutions. The system enables zero-downtime migration from on-premises databases to AWS cloud infrastructure while maintaining strict security controls and minimizing business impact during peak operational periods.

### Business Problem

Small to medium-sized financial institutions face critical challenges when migrating databases to the cloud:

- **Zero-Downtime Requirement**: Financial operations cannot tolerate service interruptions during business hours
- **Security Compliance**: Sensitive financial data requires encrypted transit and strict access controls
- **Peak Load Protection**: Database migrations must not impact critical business operations during high-traffic periods
- **Limited IT Resources**: Smaller institutions need automated solutions that minimize manual intervention
- **Regulatory Requirements**: Financial data handling must meet industry compliance standards (PCI-DSS, SOC 2, etc.)

### Solution Overview

This architecture provides an intelligent, automated database migration system that:

1. **Automatically pauses replication** during peak business hours when source database load is high
2. **Resumes replication** during low-traffic periods to minimize business impact
3. **Encrypts all data in transit** through secure VPN tunnels
4. **Monitors continuously** with real-time metrics and alerting
5. **Handles failures gracefully** with automatic retry logic and admin notifications
6. **Operates autonomously** with minimal manual intervention required

## Architecture Overview

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                  On-Premises Financial Institution                  │
│                                                                     │
│  ┌──────────────────┐         ┌─────────────────────┐            │
│  │ Production       │◄────────│ Monitoring Agent    │            │
│  │ Database         │         │ (Load Metrics)      │            │
│  │ (Core Banking)   │         └──────────┬──────────┘            │
│  └────────┬─────────┘                    │                        │
│           │                              │                        │
└───────────┼──────────────────────────────┼────────────────────────┘
            │                              │
            │ Encrypted VPN Tunnel         │ Secure Metrics
            │ (AES-256)                    │ Publishing
            │                              │
┌───────────▼──────────────────────────────▼────────────────────────┐
│                        AWS Cloud (Secure VPC)                      │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐ │
│  │                    Private Subnet (Isolated)                  │ │
│  │                                                               │ │
│  │  ┌────────────────────────────────────────────────────────┐ │ │
│  │  │      DMS Replication Instance                          │ │ │
│  │  │  ┌────────────┐         ┌──────────────┐             │ │ │
│  │  │  │ Full Load  │────────►│ CDC Engine   │             │ │ │
│  │  │  │ Migration  │         │ (Real-time)  │             │ │ │
│  │  │  └────────────┘         └──────────────┘             │ │ │
│  │  └──────────────────────────────┬─────────────────────────┘ │ │
│  │                                 │                           │ │
│  └─────────────────────────────────┼───────────────────────────┘ │
│                                    │                             │
│                                    ▼                             │
│                       ┌─────────────────────────┐               │
│                       │   Target Database       │               │
│                       │   (RDS/Aurora)          │               │
│                       │   - Encrypted at rest   │               │
│                       │   - Automated backups   │               │
│                       └─────────────────────────┘               │
│                                                                   │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │              Intelligent Orchestration Layer               │ │
│  │                                                             │ │
│  │  ┌──────────────┐    ┌─────────────────┐   ┌───────────┐ │ │
│  │  │ CloudWatch   │───►│ Load Threshold  │──►│ SNS Topic │ │ │
│  │  │ Metrics      │    │ Alarms          │   └─────┬─────┘ │ │
│  │  │ - Connections│    │ - High Load     │         │       │ │
│  │  │ - CPU Usage  │    │ - Low Load      │         │       │ │
│  │  └──────────────┘    └─────────────────┘         │       │ │
│  │                                                   ▼       │ │
│  │                                      ┌──────────────────┐│ │
│  │                                      │ Step Functions   ││ │
│  │                                      │ State Machine    ││ │
│  │                                      │ - Retry Logic    ││ │
│  │                                      │ - Error Handling ││ │
│  │                                      └────────┬─────────┘│ │
│  │                                               ▼          │ │
│  │                                      ┌──────────────────┐│ │
│  │                                      │ DMS Controller   ││ │
│  │                                      │ Lambda           ││ │
│  │                                      │ - Start/Stop     ││ │
│  │                                      │ - Idempotent     ││ │
│  │                                      └──────────────────┘│ │
│  │                                                           │ │
│  │  ┌─────────────────────────────────────────────────────┐│ │
│  │  │  Admin Alert System (Critical Notifications)        ││ │
│  │  │  - Email, SMS, PagerDuty Integration                ││ │
│  │  └─────────────────────────────────────────────────────┘│ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
```

### Key Architectural Principles

1. **Security First**: All data encrypted in transit and at rest, minimal attack surface
2. **Business Continuity**: Automatic load detection prevents migration from impacting operations
3. **Resilience**: Automatic retry logic and graceful degradation
4. **Observability**: Comprehensive monitoring and alerting at every layer
5. **Automation**: Minimal manual intervention required for day-to-day operations

## Core Components

### 1. Secure Connectivity Layer

**Purpose**: Establish encrypted, compliant connectivity between on-premises and AWS

**Components**:

- **Customer Gateway (CGW)**: On-premises VPN endpoint
  - Supports industry-standard VPN devices (Cisco, Juniper, Palo Alto, etc.)
  - Configured with institution's public IP address
  
- **Virtual Private Gateway (VGW)**: AWS-side VPN endpoint
  - Attached to VPC for secure routing
  - Supports redundant tunnels for high availability

- **VPN Connection**: IPsec tunnels with enterprise-grade encryption
  - Encryption: AES-256-GCM
  - Authentication: Pre-shared keys (PSK) or certificate-based
  - Integrity: SHA-256 HMAC
  - Perfect Forward Secrecy (PFS): Enabled
  - Redundancy: Dual tunnels for automatic failover

**Security Features**:
- No public internet exposure of database traffic
- Encrypted tunnel prevents man-in-the-middle attacks
- Supports compliance with PCI-DSS, HIPAA, SOC 2
- Regular key rotation capabilities

### 2. Data Replication Layer

**AWS Database Migration Service (DMS)**

**Purpose**: Execute secure, reliable database migration with minimal downtime

**Key Features**:

- **Full Load Migration**: Initial bulk data transfer
  - Parallel table loading for faster migration
  - Automatic schema conversion for heterogeneous migrations
  - Progress tracking and resumable operations

- **Change Data Capture (CDC)**: Real-time replication
  - Captures ongoing transactions from source database
  - Maintains data consistency during migration
  - Low-latency replication (typically < 60 seconds)

- **Supported Database Engines**:
  - **Source**: Oracle, SQL Server, PostgreSQL, MySQL, MariaDB
  - **Target**: Amazon RDS, Amazon Aurora, Amazon Redshift
  - **Heterogeneous**: Automatic schema conversion between different engines

**Configuration**:

- **Instance Sizing**: Right-sized for workload (t3.medium to r5.2xlarge)
- **Network Placement**: Private subnet with no internet access
- **Storage**: Sufficient IOPS for transaction log processing
- **Multi-AZ**: Optional for production high-availability requirements

**Security Controls**:
- Encrypted connections to source and target databases
- IAM-based access control
- VPC security groups restrict network access
- CloudWatch Logs for audit trail

### 3. Intelligent Monitoring Layer

**Monitoring Agent (On-Premises)**

**Purpose**: Collect real-time load metrics from production database

**Metrics Collected**:

- **Active Connections**: Current number of database connections
  - Critical indicator of database load
  - Used to trigger replication pause/resume

- **CPU Utilization**: Database server CPU usage percentage
  - Secondary indicator for load assessment
  - Helps identify resource constraints

- **Transaction Rate** (Optional): Transactions per second
  - Additional context for load patterns
  - Useful for capacity planning

**Implementation**:
- Lightweight Python/Bash script
- Minimal resource footprint (< 1% CPU, < 50MB RAM)
- Runs as system service with automatic restart
- Publishes metrics every 60 seconds (configurable)

**Security**:
- Read-only database access
- AWS credentials stored securely (IAM role or encrypted config)
- TLS encryption for CloudWatch API calls

**CloudWatch Integration**

**Custom Metrics**:
- Namespace: `Custom/OnPremDB`
- Dimensions: `DatabaseInstance`, `Environment`
- Retention: 15 months (CloudWatch standard)

**Alarms**:

- **HighLoadAlarm**: Triggers when connections exceed threshold
  - Threshold: 70% of max connections (configurable)
  - Evaluation: 2 consecutive periods (2 minutes)
  - Action: Pause DMS replication

- **LowLoadAlarm**: Triggers when connections fall below threshold
  - Threshold: 30% of max connections (configurable)
  - Evaluation: 3 consecutive periods (3 minutes)
  - Action: Resume DMS replication

- **VPN Tunnel Down**: Alerts on connectivity loss
  - Immediate notification to administrators
  - Prevents data inconsistency

### 4. Orchestration Layer

**AWS Step Functions State Machine**

**Purpose**: Coordinate DMS control operations with intelligent retry logic

**Workflow**:

1. **Trigger**: CloudWatch Alarm publishes to SNS
2. **Invoke**: Lambda function called with action (start/stop)
3. **Retry**: Automatic retry on transient failures
   - 3 attempts with exponential backoff
   - Initial delay: 10 seconds
   - Backoff rate: 2.0 (10s, 20s, 40s)
4. **Notify**: Admin alert on exhausted retries

**Error Handling**:
- **Transient Errors**: Automatic retry (InvalidResourceStateException, ResourceInUseException)
- **Permanent Errors**: Immediate admin notification (ResourceNotFoundException, AccessDeniedException)
- **Timeout Protection**: Maximum execution time limits

**Benefits**:
- Decouples alarm triggers from control logic
- Provides visibility into execution history
- Enables complex workflows without code changes
- Built-in error handling and retry mechanisms

### 5. Control Layer

**DMS Controller Lambda Function**

**Purpose**: Execute DMS API operations with idempotent behavior

**Core Functionality**:

```python
def lambda_handler(event, context):
    action = event.get('action')  # 'start' or 'stop'
    
    # Check current task state
    current_state = get_dms_task_state()
    
    # Idempotent handling - avoid unnecessary operations
    if action == 'start' and current_state == 'running':
        return {'status': 'already_running'}
    if action == 'stop' and current_state == 'stopped':
        return {'status': 'already_stopped'}
    
    # Execute operation
    if action == 'start':
        dms_client.start_replication_task(...)
    elif action == 'stop':
        dms_client.stop_replication_task(...)
```

**Key Features**:
- **Idempotent Operations**: Safe to call multiple times
- **State Validation**: Checks current state before acting
- **Error Classification**: Distinguishes transient vs permanent errors
- **Comprehensive Logging**: CloudWatch Logs for troubleshooting

**IAM Permissions** (Least Privilege):
```json
{
  "Effect": "Allow",
  "Action": [
    "dms:StartReplicationTask",
    "dms:StopReplicationTask",
    "dms:DescribeReplicationTasks"
  ],
  "Resource": "arn:aws:dms:*:*:task:specific-task-id"
}
```

### 6. Notification Layer

**SNS Topics**

**Control Topic**:
- Receives CloudWatch Alarm notifications
- Triggers Step Functions state machine
- Message format: `{"action": "start"}` or `{"action": "stop"}`

**Admin Alert Topic**:
- Critical failure notifications
- Subscribers: Email, SMS, PagerDuty, Slack
- Includes detailed error context and recommended actions

**Alert Message Structure**:
```json
{
  "severity": "CRITICAL",
  "component": "DMS-Controller",
  "operation": "stop_replication_task",
  "errorType": "InvalidResourceStateException",
  "errorMessage": "Task is in 'stopping' state",
  "retryAttempts": 3,
  "recommendedAction": "Check DMS console for task state"
}
```

## Operational Workflows

### Normal Operation: High Load Detected

```
1. Business Hours Begin
   └─► Database connections increase
       └─► Monitoring Agent detects high load
           └─► Publishes metrics to CloudWatch
               └─► HighLoadAlarm threshold exceeded (2 consecutive periods)
                   └─► Alarm publishes to Control SNS Topic
                       └─► Step Functions state machine starts
                           └─► DMS Controller Lambda invoked (action='stop')
                               └─► Lambda checks current state
                                   └─► DMS task stopped
                                       └─► Replication pauses
                                           └─► Source database load stabilizes
```

**Timeline**: Typically 2-3 minutes from threshold breach to replication pause

**Business Impact**: Zero - replication pauses automatically before impacting operations

### Normal Operation: Low Load Detected

```
1. Off-Peak Hours Begin
   └─► Database connections decrease
       └─► Monitoring Agent detects low load
           └─► Publishes metrics to CloudWatch
               └─► LowLoadAlarm threshold breached (3 consecutive periods)
                   └─► Alarm publishes to Control SNS Topic
                       └─► Step Functions state machine starts
                           └─► DMS Controller Lambda invoked (action='start')
                               └─► Lambda checks current state
                                   └─► DMS task started
                                       └─► Replication resumes
                                           └─► Replication lag begins decreasing
```

**Timeline**: Typically 3-4 minutes from threshold breach to replication resume

**Catch-Up**: System automatically catches up on changes accumulated during pause

### Failure Scenario: Transient Error

```
1. Control Operation Initiated
   └─► Lambda invokes DMS API
       └─► DMS returns InvalidResourceStateException (task is 'stopping')
           └─► Lambda propagates error to Step Functions
               └─► Step Functions catches error
                   └─► Wait 10 seconds (Retry 1)
                       └─► Lambda invoked again
                           └─► DMS returns same error
                               └─► Wait 20 seconds (Retry 2)
                                   └─► Lambda invoked again
                                       └─► Operation succeeds
                                           └─► Execution completes successfully
```

**Resolution**: Automatic - no admin intervention required

**Logging**: All retry attempts logged in CloudWatch for post-incident analysis

### Failure Scenario: Permanent Error

```
1. Control Operation Initiated
   └─► Lambda invokes DMS API
       └─► DMS returns ResourceNotFoundException (task deleted)
           └─► Lambda propagates error to Step Functions
               └─► Step Functions catches error
                   └─► Wait 10 seconds (Retry 1)
                       └─► Lambda invoked again
                           └─► Same error (permanent)
                               └─► Wait 20 seconds (Retry 2)
                                   └─► Lambda invoked again
                                       └─► Same error (permanent)
                                           └─► Wait 40 seconds (Retry 3)
                                               └─► Lambda invoked again
                                                   └─► Same error (permanent)
                                                       └─► Step Functions transitions to NotifyAdmin state
                                                           └─► Critical alert published to Admin SNS
                                                               └─► Administrators notified via email/SMS
                                                                   └─► Manual investigation required
```

**Resolution**: Manual - admin investigates and resolves root cause

**Notification**: Detailed error context provided for rapid troubleshooting

## Security Architecture

### Defense in Depth

**Layer 1: Network Security**
- VPN tunnel with AES-256 encryption
- Private subnets with no internet gateway
- Security groups with least-privilege rules
- Network ACLs for additional filtering

**Layer 2: Identity and Access Management**
- IAM roles with minimal required permissions
- No long-term credentials in code
- Service-to-service authentication via IAM
- Regular access reviews and audits

**Layer 3: Data Protection**
- Encryption in transit (TLS 1.2+)
- Encryption at rest (AES-256)
- Database credentials in AWS Secrets Manager
- Automated credential rotation

**Layer 4: Monitoring and Auditing**
- CloudWatch Logs for all API calls
- AWS CloudTrail for audit trail
- VPC Flow Logs for network traffic analysis
- Automated anomaly detection

### Compliance Considerations

**PCI-DSS**:
- Encrypted data transmission (Requirement 4.1)
- Access control and authentication (Requirement 7, 8)
- Network segmentation (Requirement 1.3)
- Logging and monitoring (Requirement 10)

**SOC 2**:
- Security: Encryption, access controls, monitoring
- Availability: High availability architecture, failover
- Confidentiality: Data encryption, access restrictions
- Processing Integrity: Data validation, error handling

**GDPR** (if applicable):
- Data encryption (Article 32)
- Access controls (Article 32)
- Audit logging (Article 30)
- Data residency controls (Article 44-50)

## Scalability and Performance

### Performance Characteristics

**Replication Throughput**:
- Full Load: 10,000-50,000 rows/second (depends on instance size)
- CDC: < 60 seconds latency under normal load
- Batch processing: Configurable commit rates

**Monitoring Overhead**:
- Agent CPU: < 1%
- Agent Memory: < 50MB
- Network: < 1KB/minute to CloudWatch

**Control Latency**:
- Alarm detection: 2-3 minutes
- Lambda execution: < 3 seconds
- DMS state transition: 30-60 seconds
- Total response time: 3-5 minutes

### Scaling Considerations

**Vertical Scaling** (Single Database):
- DMS instance: t3.medium → r5.2xlarge
- Supports databases up to 10TB
- Handles up to 100,000 transactions/second

**Horizontal Scaling** (Multiple Databases):
- Deploy separate DMS tasks per database
- Share monitoring and orchestration infrastructure
- Independent load thresholds per database

## Cost Optimization

### Cost Components

**AWS Services**:
- DMS Replication Instance: $0.15-$2.00/hour (depends on size)
- Data Transfer: $0.09/GB (VPN to AWS)
- Lambda: $0.20 per 1M requests (minimal)
- Step Functions: $0.025 per 1,000 state transitions (minimal)
- CloudWatch: $0.30 per custom metric (minimal)
- VPN Connection: $0.05/hour per tunnel

**Estimated Monthly Cost** (Medium Workload):
- DMS Instance (r5.large): ~$350
- VPN Connection: ~$72
- Data Transfer (100GB): ~$9
- Other Services: ~$10
- **Total: ~$440/month**

### Cost Optimization Strategies

1. **Right-Size DMS Instance**: Start small, scale as needed
2. **Stop During Non-Migration**: Stop DMS when not actively migrating
3. **Use Single-AZ**: For non-production environments
4. **Optimize Data Transfer**: Compress data, filter unnecessary tables
5. **CloudWatch Logs Retention**: Set appropriate retention periods

## Disaster Recovery

### Backup Strategy

**Infrastructure as Code**:
- All infrastructure defined in Terraform
- Version controlled in Git
- Enables rapid redeployment

**Configuration Backups**:
- DMS task settings exported regularly
- Lambda function code in version control
- Step Functions definition in version control

**Data Backups**:
- Target database: Automated RDS snapshots
- Retention: 7-35 days (configurable)
- Cross-region replication (optional)

### Recovery Procedures

**Scenario 1: DMS Instance Failure**
- RTO: 30 minutes
- RPO: 0 (CDC captures all changes)
- Procedure: Restore from snapshot or create new instance

**Scenario 2: VPN Tunnel Failure**
- RTO: 5 minutes (automatic failover to second tunnel)
- RPO: 0
- Procedure: Automatic - no manual intervention

**Scenario 3: Complete Region Failure**
- RTO: 4 hours
- RPO: 15 minutes (last CloudWatch metric)
- Procedure: Redeploy infrastructure in alternate region

## Future Enhancements

### Planned Improvements

1. **Multi-Database Support**: Manage multiple database migrations from single control plane
2. **Advanced Scheduling**: Time-based replication windows (e.g., only replicate 10 PM - 6 AM)
3. **Predictive Load Analysis**: Machine learning to predict load patterns and optimize scheduling
4. **Self-Service Portal**: Web UI for business users to monitor migration progress
5. **Automated Validation**: Continuous data consistency checks between source and target
6. **Cost Analytics**: Detailed cost tracking and optimization recommendations

### Technology Roadmap

- **Q1 2026**: Multi-database orchestration
- **Q2 2026**: Advanced scheduling and ML-based optimization
- **Q3 2026**: Self-service portal and enhanced monitoring
- **Q4 2026**: Automated validation and cost analytics

## Conclusion

This architecture provides small to medium-sized financial institutions with an enterprise-grade, secure, and intelligent database migration solution. By automatically adapting to business load patterns, the system ensures zero-downtime migration while maintaining strict security and compliance requirements.

The combination of AWS managed services (DMS, Step Functions, CloudWatch) with custom orchestration logic creates a resilient, scalable, and cost-effective solution that minimizes manual intervention and operational risk.

For deployment instructions, see [DEPLOYMENT.md](DEPLOYMENT.md).  
For operational procedures, see [OPERATIONS.md](OPERATIONS.md).
