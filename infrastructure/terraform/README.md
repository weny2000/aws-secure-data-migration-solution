# AWS DMS Load-Aware Migration - Terraform Infrastructure

This directory contains the Terraform configuration for deploying the AWS DMS Load-Aware Migration infrastructure.

## Overview

The Terraform configuration provisions the following AWS resources:

### Networking Infrastructure
- VPC with public and private subnets
- Internet Gateway and NAT Gateway
- Route tables and associations
- VPN Gateway and Customer Gateway
- Site-to-Site VPN connection

### DMS Infrastructure
- DMS Replication Instance
- DMS Source Endpoint (on-premises database)
- DMS Target Endpoint (RDS/Aurora)
- DMS Replication Task (Full Load + CDC)
- Security groups with least-privilege access

### Monitoring and Orchestration
- CloudWatch Alarms (High Load and Low Load)
- SNS Topics (Control and Admin Alert)
- Lambda Functions (DMS Controller and SNS Bridge)
- Step Functions State Machine
- CloudWatch Log Groups

### IAM Roles and Policies (Least-Privilege)
- DMS VPC Management Role
- Lambda Execution Roles
- Step Functions Execution Role
- Monitoring Agent IAM User with CloudWatch PutMetricData permissions

## Prerequisites

1. **Terraform**: Version 1.0 or higher
2. **AWS CLI**: Configured with appropriate credentials
3. **AWS Account**: With permissions to create the required resources
4. **On-Premises Infrastructure**:
   - Public IP address for VPN endpoint
   - Network CIDR block
   - Source database connection details

## File Structure

```
infrastructure/terraform/
├── main.tf                    # Main infrastructure definitions
├── variables.tf               # Variable declarations
├── outputs.tf                 # Output definitions
├── terraform.tfvars.example   # Example variable values
└── README.md                  # This file
```

## Configuration Steps

### 1. Copy Example Variables File

```bash
cp terraform.tfvars.example terraform.tfvars
```

### 2. Edit terraform.tfvars

Update the following required variables:

**Networking:**
- `customer_gateway_ip`: Your on-premises public IP address
- `onprem_cidr`: Your on-premises network CIDR block

**Source Database (On-Premises):**
- `source_db_engine`: Database engine (postgres, mysql, oracle, sqlserver)
- `source_db_host`: Hostname or IP of source database
- `source_db_port`: Database port
- `source_db_name`: Database name
- `source_db_username`: Database username
- `source_db_password`: Database password (use Secrets Manager in production)

**Target Database (AWS):**
- `target_db_engine`: Database engine
- `target_db_host`: RDS/Aurora endpoint
- `target_db_port`: Database port
- `target_db_name`: Database name
- `target_db_username`: Database username
- `target_db_password`: Database password (use Secrets Manager in production)

**Monitoring:**
- `admin_email`: Email address for critical alerts
- `high_load_threshold`: Connection count to trigger DMS stop
- `low_load_threshold`: Connection count to trigger DMS start

### 3. Initialize Terraform

```bash
terraform init
```

This downloads the required provider plugins (AWS, null).

### 4. Validate Configuration

```bash
terraform validate
```

Ensures the configuration syntax is correct.

### 5. Review Execution Plan

```bash
terraform plan
```

Review the resources that will be created. Verify:
- Network configuration matches your requirements
- Database connection details are correct
- Alarm thresholds are appropriate for your workload

### 6. Apply Configuration

```bash
terraform apply
```

Type `yes` when prompted to create the resources.

**Note**: The initial apply will take 15-30 minutes due to:
- VPN connection establishment
- DMS Replication Instance provisioning
- Endpoint connectivity testing

## Important Notes

### Lambda Deployment Package

Before running `terraform apply`, you must create the Lambda deployment package:

```bash
# From the project root
cd src/lambda/dms_controller
zip -r ../../../lambda_deployment.zip .
```

The Terraform configuration expects the file at `lambda_deployment.zip` in the project root.

### DMS Task Start Behavior

The DMS replication task is created but **not started automatically**. This is intentional - the task will be controlled by the Step Functions state machine based on CloudWatch alarms.

To manually start the task for initial testing:
```bash
aws dms start-replication-task \
  --replication-task-arn <task-arn> \
  --start-replication-task-type start-replication
```

### VPN Configuration

After Terraform creates the VPN connection, you must configure your on-premises VPN device:

1. Download the VPN configuration:
   ```bash
   aws ec2 describe-vpn-connections --vpn-connection-ids <vpn-id>
   ```

2. Configure your on-premises VPN device with:
   - Tunnel IP addresses (from Terraform outputs)
   - Pre-shared keys (from Terraform outputs - sensitive)
   - IPsec parameters (AES-256, SHA-256)

3. Verify tunnel status:
   ```bash
   aws ec2 describe-vpn-connections --vpn-connection-ids <vpn-id> \
     --query 'VpnConnections[0].VgwTelemetry'
   ```

### Monitoring Agent Setup

After infrastructure deployment:

1. Retrieve monitoring agent credentials:
   ```bash
   aws secretsmanager get-secret-value \
     --secret-id <environment>/monitoring-agent/credentials
   ```

2. Install the monitoring agent on your on-premises server (see `src/monitoring_agent/README.md`)

3. Configure the agent with the retrieved credentials

## Outputs

After successful deployment, Terraform provides the following outputs:

### Networking
- `vpc_id`: VPC identifier
- `vpn_connection_id`: VPN connection identifier
- `vpn_connection_tunnel1_address`: Tunnel 1 public IP
- `vpn_connection_tunnel2_address`: Tunnel 2 public IP

### DMS
- `dms_replication_instance_arn`: Replication instance ARN
- `dms_replication_task_arn`: Replication task ARN (needed for Lambda)

### Monitoring
- `lambda_function_arn`: DMS Controller Lambda ARN
- `state_machine_arn`: Step Functions state machine ARN
- `control_sns_topic_arn`: Control SNS topic ARN
- `admin_alert_sns_topic_arn`: Admin alert SNS topic ARN

### IAM
- `monitoring_agent_access_key_id`: Access key for monitoring agent
- `monitoring_agent_secret_access_key`: Secret key for monitoring agent
- `monitoring_agent_credentials_secret_arn`: Secrets Manager ARN

View all outputs:
```bash
terraform output
```

View specific output:
```bash
terraform output dms_replication_task_arn
```

## Customization

### Table Mappings

To replicate specific tables/schemas, modify the `dms_table_mappings` variable in `terraform.tfvars`:

```hcl
dms_table_mappings = <<EOF
{
  "rules": [
    {
      "rule-type": "selection",
      "rule-id": "1",
      "rule-name": "include-specific-schema",
      "object-locator": {
        "schema-name": "public",
        "table-name": "%"
      },
      "rule-action": "include"
    },
    {
      "rule-type": "selection",
      "rule-id": "2",
      "rule-name": "exclude-audit-tables",
      "object-locator": {
        "schema-name": "public",
        "table-name": "audit_%"
      },
      "rule-action": "exclude"
    }
  ]
}
EOF
```

### Alarm Thresholds

Adjust alarm thresholds based on your database capacity:

```hcl
high_load_threshold = 200  # 70% of max connections (if max = 300)
low_load_threshold  = 90   # 30% of max connections
```

### DMS Instance Sizing

Choose appropriate instance class based on workload:

- `dms.t3.medium`: Small databases, low throughput
- `dms.r5.large`: Medium databases, moderate throughput
- `dms.r5.xlarge`: Large databases, high throughput
- `dms.r5.2xlarge`: Very large databases, very high throughput

## Maintenance

### Updating Infrastructure

1. Modify the Terraform configuration files
2. Run `terraform plan` to review changes
3. Run `terraform apply` to apply changes

### Destroying Infrastructure

**WARNING**: This will delete all resources and data.

```bash
terraform destroy
```

Type `yes` when prompted.

## Troubleshooting

### VPN Connection Not Establishing

- Verify on-premises VPN device configuration
- Check security group rules allow IPsec traffic (UDP 500, 4500)
- Verify BGP ASN matches on both sides
- Check CloudWatch Logs for VPN connection events

### DMS Endpoint Connection Failures

- Verify VPN tunnel is UP
- Check security group allows traffic on database port
- Test connectivity from DMS instance to database
- Verify database credentials are correct

### Lambda Function Errors

- Check CloudWatch Logs: `/aws/lambda/<environment>-dms-controller`
- Verify IAM permissions are correct
- Ensure DMS task ARN is correct in environment variables

### Step Functions Execution Failures

- Check CloudWatch Logs: `/aws/states/<environment>-dms-control`
- Verify Lambda function is responding correctly
- Check SNS topic permissions

## Security Best Practices

1. **Secrets Management**: Use AWS Secrets Manager for database passwords instead of hardcoding in `terraform.tfvars`
2. **State File**: Store Terraform state in S3 with encryption and versioning enabled
3. **Access Keys**: Rotate monitoring agent access keys regularly
4. **VPN**: Use strong pre-shared keys and certificate-based authentication
5. **Network**: Restrict security group rules to minimum required access

## Cost Optimization

- Use smaller DMS instance classes for development/testing
- Stop DMS replication instance when not in use (development only)
- Use single-AZ deployment for non-production environments
- Monitor CloudWatch Logs retention periods

## Support

For issues or questions:
1. Check CloudWatch Logs for error messages
2. Review AWS DMS documentation
3. Consult the design document: `.kiro/specs/aws-dms-load-aware-migration/design.md`
4. Review requirements: `.kiro/specs/aws-dms-load-aware-migration/requirements.md`
