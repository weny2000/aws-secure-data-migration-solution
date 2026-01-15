# Deployment Guide

This guide provides step-by-step instructions for deploying the AWS DMS Load-Aware Migration system.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Pre-Deployment Checklist](#pre-deployment-checklist)
3. [Deployment Steps](#deployment-steps)
4. [Post-Deployment Configuration](#post-deployment-configuration)
5. [Verification](#verification)
6. [Rollback Procedures](#rollback-procedures)

## Prerequisites

### AWS Account Requirements

- AWS account with administrative access or permissions to create:
  - VPC, Subnets, Route Tables, Internet Gateway, NAT Gateway
  - VPN Gateway, Customer Gateway, VPN Connection
  - DMS Replication Instance, Endpoints, and Tasks
  - Lambda Functions
  - Step Functions State Machines
  - CloudWatch Alarms and Log Groups
  - SNS Topics and Subscriptions
  - IAM Roles and Policies
  - Secrets Manager Secrets

### Software Requirements

- **Terraform**: Version 1.0 or higher
  ```bash
  terraform --version
  ```

- **AWS CLI**: Version 2.x
  ```bash
  aws --version
  aws configure list  # Verify credentials are configured
  ```

- **Python**: Version 3.11 or higher
  ```bash
  python --version
  ```

- **Git**: For cloning the repository
  ```bash
  git --version
  ```

### On-Premises Requirements

- **Public IP Address**: Static public IP for VPN endpoint
- **VPN Device**: Compatible with AWS Site-to-Site VPN (IPsec)
- **Network Access**: Ability to configure routing and firewall rules
- **Source Database**: PostgreSQL, MySQL, Oracle, or SQL Server
- **Monitoring Server**: Linux/Windows server for monitoring agent
  - Python 3.11+ installed
  - Network access to source database
  - Outbound HTTPS access to AWS CloudWatch API

### Network Requirements

- **On-Premises CIDR**: Non-overlapping with AWS VPC CIDR (default: 10.0.0.0/16)
- **Firewall Rules**:
  - Allow UDP 500, 4500 for IPsec VPN
  - Allow database port (PostgreSQL: 5432, MySQL: 3306, etc.)
  - Allow HTTPS (443) for CloudWatch API

## Pre-Deployment Checklist

Before starting deployment, gather the following information:

### Network Information

- [ ] On-premises public IP address: `_________________`
- [ ] On-premises network CIDR: `_________________`
- [ ] AWS region for deployment: `_________________`
- [ ] VPC CIDR block (default: 10.0.0.0/16): `_________________`

### Source Database Information

- [ ] Database engine (postgres/mysql/oracle/sqlserver): `_________________`
- [ ] Database hostname/IP: `_________________`
- [ ] Database port: `_________________`
- [ ] Database name: `_________________`
- [ ] Database username: `_________________`
- [ ] Database password: `_________________`
- [ ] Maximum connections: `_________________`

### Target Database Information

- [ ] Database engine: `_________________`
- [ ] RDS/Aurora endpoint: `_________________`
- [ ] Database port: `_________________`
- [ ] Database name: `_________________`
- [ ] Database username: `_________________`
- [ ] Database password: `_________________`

### Monitoring Configuration

- [ ] Admin email for alerts: `_________________`
- [ ] High load threshold (connections): `_________________`
- [ ] Low load threshold (connections): `_________________`
- [ ] Environment name (prod/staging/dev): `_________________`

### AWS Configuration

- [ ] AWS Account ID: `_________________`
- [ ] AWS Region: `_________________`
- [ ] AWS CLI profile name: `_________________`

## Deployment Steps

### Step 1: Clone Repository

```bash
git clone <repository-url>
cd aws-dms-load-aware-migration
```

### Step 2: Prepare Lambda Deployment Package

The Lambda function must be packaged with its dependencies before Terraform deployment.

**On Linux/Mac:**
```bash
cd src/lambda/dms_controller
chmod +x package.sh
./package.sh
cd ../../..
```

**On Windows:**
```powershell
cd src\lambda\dms_controller
.\package.ps1
cd ..\..\..
```

This creates `lambda_deployment.zip` in the project root directory.

**Verify the package:**
```bash
# Linux/Mac
unzip -l lambda_deployment.zip

# Windows
tar -tf lambda_deployment.zip
```

Expected contents:
- `handler.py`
- `boto3/` (and other dependencies)

### Step 3: Configure Terraform Variables

```bash
cd infrastructure/terraform
cp terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars` with your configuration:

```hcl
# Environment
environment = "prod"  # or "staging", "dev"
aws_region  = "us-east-1"

# Networking
customer_gateway_ip = "203.0.113.1"  # Your public IP
onprem_cidr        = "192.168.0.0/16"  # Your on-premises network

# Source Database (On-Premises)
source_db_engine   = "postgres"  # postgres, mysql, oracle, sqlserver
source_db_host     = "db.example.com"
source_db_port     = 5432
source_db_name     = "production_db"
source_db_username = "dms_user"
source_db_password = "CHANGE_ME"  # Use Secrets Manager in production

# Target Database (AWS RDS/Aurora)
target_db_engine   = "postgres"
target_db_host     = "mydb.cluster-xxxxx.us-east-1.rds.amazonaws.com"
target_db_port     = 5432
target_db_name     = "target_db"
target_db_username = "admin"
target_db_password = "CHANGE_ME"  # Use Secrets Manager in production

# DMS Configuration
dms_instance_class     = "dms.r5.large"  # Adjust based on workload
dms_allocated_storage  = 100  # GB
dms_multi_az          = false  # Set true for production

# Monitoring
admin_email         = "admin@example.com"
high_load_threshold = 210  # 70% of 300 max connections
low_load_threshold  = 90   # 30% of 300 max connections

# Table Mappings (optional - customize as needed)
# See infrastructure/terraform/variables.tf for default
```

**Security Best Practice**: For production, use AWS Secrets Manager:

```hcl
# Instead of hardcoding passwords, reference secrets:
source_db_password = data.aws_secretsmanager_secret_version.source_db.secret_string
target_db_password = data.aws_secretsmanager_secret_version.target_db.secret_string
```

### Step 4: Initialize Terraform

```bash
terraform init
```

Expected output:
```
Initializing the backend...
Initializing provider plugins...
- Finding hashicorp/aws versions matching "~> 5.0"...
- Installing hashicorp/aws v5.x.x...
Terraform has been successfully initialized!
```

### Step 5: Validate Configuration

```bash
terraform validate
```

Expected output:
```
Success! The configuration is valid.
```

### Step 6: Review Execution Plan

```bash
terraform plan -out=tfplan
```

Review the plan carefully. Verify:
- [ ] VPC and subnet CIDR blocks are correct
- [ ] VPN configuration matches your on-premises setup
- [ ] Database connection details are correct
- [ ] Alarm thresholds are appropriate
- [ ] IAM permissions follow least-privilege principle
- [ ] Resource names include correct environment prefix

**Expected resource count**: Approximately 40-50 resources will be created.

### Step 7: Apply Infrastructure

```bash
terraform apply tfplan
```

Type `yes` when prompted.

**Deployment time**: 15-30 minutes

The deployment will:
1. Create VPC and networking (2-3 minutes)
2. Establish VPN connection (5-10 minutes)
3. Provision DMS Replication Instance (10-15 minutes)
4. Create DMS endpoints and task (2-3 minutes)
5. Deploy Lambda function (1 minute)
6. Create Step Functions state machine (1 minute)
7. Configure CloudWatch alarms and SNS topics (1-2 minutes)

**Monitor progress**:
```bash
# In another terminal, watch CloudWatch Logs
aws logs tail /aws/terraform/deployment --follow
```

### Step 8: Save Terraform Outputs

```bash
terraform output > ../../deployment-outputs.txt
terraform output -json > ../../deployment-outputs.json
```

Important outputs to note:
- `dms_replication_task_arn`: Needed for Lambda environment variable
- `vpn_connection_id`: Needed for VPN configuration
- `vpn_tunnel_1_address`, `vpn_tunnel_2_address`: VPN tunnel IPs
- `vpn_tunnel_1_preshared_key`, `vpn_tunnel_2_preshared_key`: VPN secrets (sensitive)
- `monitoring_agent_access_key_id`, `monitoring_agent_secret_access_key`: Agent credentials

## Post-Deployment Configuration

### Step 1: Configure On-Premises VPN

#### 1.1 Download VPN Configuration

```bash
aws ec2 describe-vpn-connections \
  --vpn-connection-ids $(terraform output -raw vpn_connection_id) \
  --query 'VpnConnections[0].CustomerGatewayConfiguration' \
  --output text > vpn-config.xml
```

#### 1.2 Configure VPN Device

The configuration varies by device. General steps:

1. **Extract tunnel information** from `vpn-config.xml`:
   - Tunnel 1 IP: `$(terraform output -raw vpn_tunnel_1_address)`
   - Tunnel 2 IP: `$(terraform output -raw vpn_tunnel_2_address)`
   - Pre-shared keys: (from Terraform outputs - sensitive)

2. **Configure IPsec parameters**:
   - IKE Version: IKEv2 (preferred) or IKEv1
   - Encryption: AES-256
   - Authentication: SHA-256
   - DH Group: Group 14 or higher
   - Lifetime: 28800 seconds (8 hours)

3. **Configure routing**:
   - Static routes to AWS VPC CIDR (10.0.0.0/16)
   - Or BGP with ASN 65000 (AWS side)

4. **Apply configuration** to your VPN device

#### 1.3 Verify VPN Tunnel Status

```bash
aws ec2 describe-vpn-connections \
  --vpn-connection-ids $(terraform output -raw vpn_connection_id) \
  --query 'VpnConnections[0].VgwTelemetry'
```

Expected output (both tunnels UP):
```json
[
  {
    "Status": "UP",
    "LastStatusChange": "2025-11-30T10:00:00Z",
    "StatusMessage": "IPSEC IS UP"
  },
  {
    "Status": "UP",
    "LastStatusChange": "2025-11-30T10:00:00Z",
    "StatusMessage": "IPSEC IS UP"
  }
]
```

**Troubleshooting**: If tunnels are DOWN, see [TROUBLESHOOTING.md](TROUBLESHOOTING.md#vpn-connection-issues).

### Step 2: Test DMS Endpoint Connectivity

```bash
# Test source endpoint
aws dms test-connection \
  --replication-instance-arn $(terraform output -raw dms_replication_instance_arn) \
  --endpoint-arn $(terraform output -raw dms_source_endpoint_arn)

# Test target endpoint
aws dms test-connection \
  --replication-instance-arn $(terraform output -raw dms_replication_instance_arn) \
  --endpoint-arn $(terraform output -raw dms_target_endpoint_arn)
```

Wait 2-3 minutes, then check status:
```bash
aws dms describe-connections \
  --filters Name=endpoint-arn,Values=$(terraform output -raw dms_source_endpoint_arn)
```

Expected: `"Status": "successful"`

### Step 3: Subscribe to Admin Alert SNS Topic

```bash
aws sns subscribe \
  --topic-arn $(terraform output -raw admin_alert_sns_topic_arn) \
  --protocol email \
  --notification-endpoint admin@example.com
```

**Confirm subscription**: Check your email and click the confirmation link.

**Additional subscriptions** (optional):
```bash
# SMS
aws sns subscribe \
  --topic-arn $(terraform output -raw admin_alert_sns_topic_arn) \
  --protocol sms \
  --notification-endpoint +1234567890

# Slack (via HTTPS endpoint)
aws sns subscribe \
  --topic-arn $(terraform output -raw admin_alert_sns_topic_arn) \
  --protocol https \
  --notification-endpoint https://hooks.slack.com/services/YOUR/WEBHOOK/URL
```

### Step 4: Install Monitoring Agent

#### 4.1 Prepare On-Premises Server

```bash
# Install Python 3.11+ if not already installed
python3 --version

# Install pip
curl https://bootstrap.pypa.io/get-pip.py -o get-pip.py
python3 get-pip.py
```

#### 4.2 Copy Monitoring Agent Code

```bash
# From your deployment machine
scp -r src/monitoring_agent user@monitoring-server:/opt/dms-monitoring/
scp requirements.txt user@monitoring-server:/opt/dms-monitoring/
```

#### 4.3 Install Dependencies

```bash
# On monitoring server
cd /opt/dms-monitoring
pip3 install -r requirements.txt
```

#### 4.4 Configure AWS Credentials

```bash
# Create credentials file
mkdir -p ~/.aws
cat > ~/.aws/credentials << EOF
[default]
aws_access_key_id = $(terraform output -raw monitoring_agent_access_key_id)
aws_secret_access_key = $(terraform output -raw monitoring_agent_secret_access_key)
EOF

# Set region
cat > ~/.aws/config << EOF
[default]
region = $(terraform output -raw aws_region)
EOF

# Secure credentials
chmod 600 ~/.aws/credentials
chmod 600 ~/.aws/config
```

#### 4.5 Configure Monitoring Agent

Create configuration file:
```bash
cat > /opt/dms-monitoring/config.ini << EOF
[database]
engine = postgres
host = db.example.com
port = 5432
database = production_db
username = monitoring_user
password = MONITORING_PASSWORD

[cloudwatch]
namespace = Custom/OnPremDB
database_instance = prod-db-01
environment = prod
region = us-east-1

[agent]
collection_interval = 60
max_retries = 3
EOF

# Secure configuration
chmod 600 /opt/dms-monitoring/config.ini
```

#### 4.6 Test Monitoring Agent

```bash
# Run once manually
python3 /opt/dms-monitoring/monitoring_agent/agent.py

# Check CloudWatch for metrics
aws cloudwatch get-metric-statistics \
  --namespace Custom/OnPremDB \
  --metric-name ActiveConnections \
  --dimensions Name=DatabaseInstance,Value=prod-db-01 \
  --start-time $(date -u -d '5 minutes ago' +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 60 \
  --statistics Average
```

#### 4.7 Configure as System Service

**On Linux (systemd)**:
```bash
sudo cat > /etc/systemd/system/dms-monitoring.service << EOF
[Unit]
Description=DMS Monitoring Agent
After=network.target

[Service]
Type=simple
User=monitoring
WorkingDirectory=/opt/dms-monitoring
ExecStart=/usr/bin/python3 /opt/dms-monitoring/monitoring_agent/agent.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# Enable and start service
sudo systemctl daemon-reload
sudo systemctl enable dms-monitoring
sudo systemctl start dms-monitoring

# Check status
sudo systemctl status dms-monitoring
```

**On Windows (Task Scheduler)**:
```powershell
$action = New-ScheduledTaskAction -Execute "python.exe" -Argument "C:\dms-monitoring\monitoring_agent\agent.py"
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount
Register-ScheduledTask -TaskName "DMS Monitoring Agent" -Action $action -Trigger $trigger -Principal $principal
```

### Step 5: Calibrate Alarm Thresholds

#### 5.1 Observe Baseline Metrics

Monitor your database for 24-48 hours to establish baseline:

```bash
# View connection count over time
aws cloudwatch get-metric-statistics \
  --namespace Custom/OnPremDB \
  --metric-name ActiveConnections \
  --dimensions Name=DatabaseInstance,Value=prod-db-01 \
  --start-time $(date -u -d '24 hours ago' +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 3600 \
  --statistics Average,Maximum
```

#### 5.2 Adjust Thresholds

Based on observed patterns, update alarm thresholds:

```bash
# Update high load alarm
aws cloudwatch put-metric-alarm \
  --alarm-name prod-OnPremDB-HighLoad \
  --comparison-operator GreaterThanThreshold \
  --evaluation-periods 2 \
  --metric-name ActiveConnections \
  --namespace Custom/OnPremDB \
  --period 60 \
  --statistic Average \
  --threshold 250 \
  --alarm-actions $(terraform output -raw control_sns_topic_arn)

# Update low load alarm
aws cloudwatch put-metric-alarm \
  --alarm-name prod-OnPremDB-LowLoad \
  --comparison-operator LessThanThreshold \
  --evaluation-periods 3 \
  --metric-name ActiveConnections \
  --namespace Custom/OnPremDB \
  --period 60 \
  --statistic Average \
  --threshold 100 \
  --alarm-actions $(terraform output -raw control_sns_topic_arn)
```

**Recommended thresholds**:
- High Load: 70-80% of maximum connections
- Low Load: 20-30% of maximum connections
- Evaluation Periods: High=2 (faster response), Low=3 (avoid flapping)

## Verification

### Verification Checklist

- [ ] **VPN Tunnels**: Both tunnels show "UP" status
- [ ] **DMS Endpoints**: Both source and target show "successful" connection
- [ ] **Monitoring Agent**: Metrics appearing in CloudWatch
- [ ] **CloudWatch Alarms**: Alarms created and in "OK" or "ALARM" state
- [ ] **SNS Subscriptions**: Email subscription confirmed
- [ ] **Lambda Function**: No errors in CloudWatch Logs
- [ ] **Step Functions**: State machine created successfully

### End-to-End Test

#### Test 1: Manual Lambda Invocation

```bash
aws lambda invoke \
  --function-name $(terraform output -raw lambda_function_name) \
  --payload '{"action":"stop"}' \
  response.json

cat response.json
```

Expected: `{"statusCode": 200, "status": "stopped", ...}`

#### Test 2: Manual Step Functions Execution

```bash
aws stepfunctions start-execution \
  --state-machine-arn $(terraform output -raw state_machine_arn) \
  --input '{"action":"start","source":"manual-test"}'
```

Check execution status:
```bash
aws stepfunctions describe-execution \
  --execution-arn <execution-arn-from-previous-command>
```

#### Test 3: Alarm-Triggered Workflow

Temporarily lower the high load threshold to trigger an alarm:

```bash
# Lower threshold to current connection count - 10
CURRENT=$(aws cloudwatch get-metric-statistics \
  --namespace Custom/OnPremDB \
  --metric-name ActiveConnections \
  --dimensions Name=DatabaseInstance,Value=prod-db-01 \
  --start-time $(date -u -d '5 minutes ago' +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 60 \
  --statistics Average \
  --query 'Datapoints[0].Average' \
  --output text)

aws cloudwatch put-metric-alarm \
  --alarm-name prod-OnPremDB-HighLoad \
  --threshold $(echo "$CURRENT - 10" | bc)
  # ... (other parameters same as before)
```

Wait 2-3 minutes and verify:
1. Alarm enters "ALARM" state
2. Step Functions execution starts
3. Lambda function executes
4. DMS task stops

**Restore original threshold** after test.

## Rollback Procedures

### Complete Rollback

If deployment fails or needs to be rolled back:

```bash
cd infrastructure/terraform
terraform destroy
```

Type `yes` when prompted.

**Warning**: This will delete all resources including:
- DMS replication instance and task
- Lambda functions
- Step Functions state machine
- CloudWatch alarms
- SNS topics
- VPN connection
- VPC and networking

**Data safety**: DMS task deletion does not affect source or target databases.

### Partial Rollback

To remove specific resources:

```bash
# Remove specific resource
terraform destroy -target=aws_dms_replication_task.main

# Re-apply to recreate
terraform apply
```

### Rollback Monitoring Agent

```bash
# On monitoring server
sudo systemctl stop dms-monitoring
sudo systemctl disable dms-monitoring
sudo rm /etc/systemd/system/dms-monitoring.service
sudo systemctl daemon-reload
```

## Next Steps

After successful deployment:

1. **Review Operations Runbook**: [docs/OPERATIONS.md](OPERATIONS.md)
2. **Set up monitoring dashboards**: Create CloudWatch dashboards for key metrics
3. **Schedule maintenance windows**: Plan for DMS instance updates
4. **Document custom configurations**: Record any deviations from standard deployment
5. **Train operations team**: Ensure team is familiar with troubleshooting procedures

## Support

For issues during deployment:
- Check [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
- Review CloudWatch Logs for error messages
- Verify all prerequisites are met
- Consult AWS DMS documentation
