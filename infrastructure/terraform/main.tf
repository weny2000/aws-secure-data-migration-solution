# Main Terraform configuration for AWS DMS Load-Aware Migration
# This file will contain the infrastructure definitions

terraform {
  required_version = ">= 1.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

# ============================================================================
# NETWORKING INFRASTRUCTURE
# ============================================================================

# VPC
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_hostnames = true
  enable_dns_support   = true

  tags = {
    Name        = "${var.environment}-dms-vpc"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Internet Gateway for public subnet
resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id

  tags = {
    Name        = "${var.environment}-dms-igw"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Elastic IP for NAT Gateway
resource "aws_eip" "nat" {
  domain = "vpc"

  tags = {
    Name        = "${var.environment}-dms-nat-eip"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }

  depends_on = [aws_internet_gateway.main]
}

# Public Subnet
resource "aws_subnet" "public" {
  vpc_id                  = aws_vpc.main.id
  cidr_block              = var.public_subnet_cidr
  availability_zone       = var.availability_zone
  map_public_ip_on_launch = true

  tags = {
    Name        = "${var.environment}-dms-public-subnet"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Private Subnet
resource "aws_subnet" "private" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = var.private_subnet_cidr
  availability_zone = var.availability_zone

  tags = {
    Name        = "${var.environment}-dms-private-subnet"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# NAT Gateway in public subnet
resource "aws_nat_gateway" "main" {
  allocation_id = aws_eip.nat.id
  subnet_id     = aws_subnet.public.id

  tags = {
    Name        = "${var.environment}-dms-nat-gateway"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }

  depends_on = [aws_internet_gateway.main]
}

# Route Table for Public Subnet
resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.main.id
  }

  tags = {
    Name        = "${var.environment}-dms-public-rt"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Route Table for Private Subnet
resource "aws_route_table" "private" {
  vpc_id = aws_vpc.main.id

  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.main.id
  }

  route {
    cidr_block = var.onprem_cidr
    gateway_id = aws_vpn_gateway.main.id
  }

  tags = {
    Name        = "${var.environment}-dms-private-rt"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Route Table Association - Public Subnet
resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public.id
  route_table_id = aws_route_table.public.id
}

# Route Table Association - Private Subnet
resource "aws_route_table_association" "private" {
  subnet_id      = aws_subnet.private.id
  route_table_id = aws_route_table.private.id
}

# Virtual Private Gateway
resource "aws_vpn_gateway" "main" {
  vpc_id = aws_vpc.main.id

  tags = {
    Name        = "${var.environment}-dms-vpn-gateway"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Customer Gateway (on-premises VPN endpoint)
resource "aws_customer_gateway" "main" {
  bgp_asn    = var.customer_gateway_bgp_asn
  ip_address = var.customer_gateway_ip
  type       = "ipsec.1"

  tags = {
    Name        = "${var.environment}-dms-customer-gateway"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# VPN Connection
resource "aws_vpn_connection" "main" {
  vpn_gateway_id      = aws_vpn_gateway.main.id
  customer_gateway_id = aws_customer_gateway.main.id
  type                = "ipsec.1"
  static_routes_only  = false

  tags = {
    Name        = "${var.environment}-dms-vpn-connection"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# VPN Gateway Route Propagation
resource "aws_vpn_gateway_route_propagation" "private" {
  vpn_gateway_id = aws_vpn_gateway.main.id
  route_table_id = aws_route_table.private.id
}

# ============================================================================
# DMS INFRASTRUCTURE
# ============================================================================

# Security Group for DMS Replication Instance
resource "aws_security_group" "dms" {
  name        = "${var.environment}-dms-replication-sg"
  description = "Security group for DMS replication instance"
  vpc_id      = aws_vpc.main.id

  # Outbound to source database (on-premises via VPN)
  egress {
    description = "Allow outbound to source database"
    from_port   = var.source_db_port
    to_port     = var.source_db_port
    protocol    = "tcp"
    cidr_blocks = [var.onprem_cidr]
  }

  # Outbound to target database
  egress {
    description = "Allow outbound to target database"
    from_port   = var.target_db_port
    to_port     = var.target_db_port
    protocol    = "tcp"
    cidr_blocks = [var.vpc_cidr]
  }

  # Outbound HTTPS for AWS API calls
  egress {
    description = "Allow outbound HTTPS for AWS APIs"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name        = "${var.environment}-dms-replication-sg"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# DMS Subnet Group
resource "aws_dms_replication_subnet_group" "main" {
  replication_subnet_group_id          = "${var.environment}-dms-subnet-group"
  replication_subnet_group_description = "Subnet group for DMS replication instance"
  subnet_ids                           = [aws_subnet.private.id]

  tags = {
    Name        = "${var.environment}-dms-subnet-group"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# DMS Replication Instance
resource "aws_dms_replication_instance" "main" {
  replication_instance_id    = "${var.environment}-dms-replication-instance"
  replication_instance_class = var.dms_instance_class
  allocated_storage          = var.dms_allocated_storage
  engine_version             = var.dms_engine_version

  vpc_security_group_ids      = [aws_security_group.dms.id]
  replication_subnet_group_id = aws_dms_replication_subnet_group.main.id

  publicly_accessible        = false
  multi_az                   = false
  auto_minor_version_upgrade = true

  tags = {
    Name        = "${var.environment}-dms-replication-instance"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# DMS Source Endpoint (on-premises database)
resource "aws_dms_endpoint" "source" {
  endpoint_id   = "${var.environment}-source-endpoint"
  endpoint_type = "source"
  engine_name   = var.source_db_engine

  server_name   = var.source_db_host
  port          = var.source_db_port
  database_name = var.source_db_name
  username      = var.source_db_username
  password      = var.source_db_password

  ssl_mode = "require"

  tags = {
    Name        = "${var.environment}-source-endpoint"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# DMS Target Endpoint (RDS/Aurora)
resource "aws_dms_endpoint" "target" {
  endpoint_id   = "${var.environment}-target-endpoint"
  endpoint_type = "target"
  engine_name   = var.target_db_engine

  server_name   = var.target_db_host
  port          = var.target_db_port
  database_name = var.target_db_name
  username      = var.target_db_username
  password      = var.target_db_password

  ssl_mode = "require"

  tags = {
    Name        = "${var.environment}-target-endpoint"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# DMS Replication Task (Full Load + CDC)
resource "aws_dms_replication_task" "main" {
  replication_task_id      = "${var.environment}-replication-task"
  migration_type           = "full-load-and-cdc"
  replication_instance_arn = aws_dms_replication_instance.main.replication_instance_arn
  source_endpoint_arn      = aws_dms_endpoint.source.endpoint_arn
  target_endpoint_arn      = aws_dms_endpoint.target.endpoint_arn

  table_mappings = var.dms_table_mappings

  replication_task_settings = jsonencode({
    TargetMetadata = {
      SupportLobs        = true
      FullLobMode        = false
      LobChunkSize       = 64
      LimitedSizeLobMode = true
      LobMaxSize         = 32
    }
    FullLoadSettings = {
      TargetTablePrepMode = "DROP_AND_CREATE"
      MaxFullLoadSubTasks = 8
    }
    ChangeProcessingTuning = {
      BatchApplyEnabled    = true
      BatchApplyTimeoutMin = 1
      BatchApplyTimeoutMax = 30
      MinTransactionSize   = 1000
      CommitTimeout        = 1
      MemoryLimitTotal     = 1024
      MemoryKeepTime       = 60
      StatementCacheSize   = 50
    }
    Logging = {
      EnableLogging = true
      LogComponents = [
        {
          Id       = "TRANSFORMATION"
          Severity = "LOGGER_SEVERITY_DEFAULT"
        },
        {
          Id       = "SOURCE_UNLOAD"
          Severity = "LOGGER_SEVERITY_DEFAULT"
        },
        {
          Id       = "TARGET_LOAD"
          Severity = "LOGGER_SEVERITY_DEFAULT"
        },
        {
          Id       = "SOURCE_CAPTURE"
          Severity = "LOGGER_SEVERITY_DEFAULT"
        },
        {
          Id       = "TARGET_APPLY"
          Severity = "LOGGER_SEVERITY_DEFAULT"
        }
      ]
    }
    ValidationSettings = {
      EnableValidation = true
      ValidationMode   = "ROW_LEVEL"
      ThreadCount      = 5
    }
  })

  tags = {
    Name        = "${var.environment}-replication-task"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }

  # Don't start the task automatically - it will be controlled by Step Functions
  start_replication_task = false
}

# ============================================================================
# MONITORING AND ORCHESTRATION INFRASTRUCTURE
# ============================================================================

# SNS Topic - Control (for CloudWatch alarms to trigger Step Functions)
resource "aws_sns_topic" "control" {
  name = "${var.environment}-dms-control-topic"

  tags = {
    Name        = "${var.environment}-dms-control-topic"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# SNS Topic - Admin Alert (for critical failure notifications)
resource "aws_sns_topic" "admin_alert" {
  name = "${var.environment}-dms-admin-alert-topic"

  tags = {
    Name        = "${var.environment}-dms-admin-alert-topic"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# SNS Topic Subscription - Admin Email
resource "aws_sns_topic_subscription" "admin_email" {
  topic_arn = aws_sns_topic.admin_alert.arn
  protocol  = "email"
  endpoint  = var.admin_email
}

# CloudWatch Alarm - High Load
resource "aws_cloudwatch_metric_alarm" "high_load" {
  alarm_name          = "${var.environment}-OnPremDB-HighLoad"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = var.high_load_evaluation_periods
  metric_name         = "ActiveConnections"
  namespace           = "Custom/OnPremDB"
  period              = var.alarm_period
  statistic           = "Average"
  threshold           = var.high_load_threshold
  alarm_description   = "Triggers when source database active connections exceed threshold"
  datapoints_to_alarm = var.high_load_evaluation_periods
  treat_missing_data  = "notBreaching"

  dimensions = {
    Environment = var.environment
  }

  alarm_actions = [aws_sns_topic.control.arn]

  tags = {
    Name        = "${var.environment}-high-load-alarm"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# CloudWatch Alarm - Low Load
resource "aws_cloudwatch_metric_alarm" "low_load" {
  alarm_name          = "${var.environment}-OnPremDB-LowLoad"
  comparison_operator = "LessThanThreshold"
  evaluation_periods  = var.low_load_evaluation_periods
  metric_name         = "ActiveConnections"
  namespace           = "Custom/OnPremDB"
  period              = var.alarm_period
  statistic           = "Average"
  threshold           = var.low_load_threshold
  alarm_description   = "Triggers when source database active connections fall below threshold"
  datapoints_to_alarm = var.low_load_evaluation_periods
  treat_missing_data  = "notBreaching"

  dimensions = {
    Environment = var.environment
  }

  alarm_actions = [aws_sns_topic.control.arn]

  tags = {
    Name        = "${var.environment}-low-load-alarm"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Lambda Function - DMS Controller
resource "aws_lambda_function" "dms_controller" {
  filename         = "${path.module}/../../lambda_deployment.zip"
  function_name    = "${var.environment}-dms-controller"
  role             = aws_iam_role.lambda_execution.arn
  handler          = "handler.lambda_handler"
  source_code_hash = fileexists("${path.module}/../../lambda_deployment.zip") ? filebase64sha256("${path.module}/../../lambda_deployment.zip") : null
  runtime          = var.lambda_runtime
  timeout          = var.lambda_timeout
  memory_size      = var.lambda_memory_size

  environment {
    variables = {
      DMS_TASK_ARN = aws_dms_replication_task.main.replication_task_arn
    }
  }

  tags = {
    Name        = "${var.environment}-dms-controller"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }

  depends_on = [
    aws_iam_role_policy_attachment.lambda_dms_policy,
    aws_cloudwatch_log_group.lambda_logs
  ]
}

# CloudWatch Log Group for Lambda
resource "aws_cloudwatch_log_group" "lambda_logs" {
  name              = "/aws/lambda/${var.environment}-dms-controller"
  retention_in_days = 14

  tags = {
    Name        = "${var.environment}-lambda-logs"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Step Functions State Machine
resource "aws_sfn_state_machine" "dms_control" {
  name     = "${var.environment}-dms-control-state-machine"
  role_arn = aws_iam_role.step_functions_execution.arn

  definition = templatefile("${path.module}/../step_functions/state_machine.json", {
    DMSControllerLambdaArn = aws_lambda_function.dms_controller.arn
    AdminAlertSNSTopicArn  = aws_sns_topic.admin_alert.arn
  })

  logging_configuration {
    log_destination        = "${aws_cloudwatch_log_group.step_functions_logs.arn}:*"
    include_execution_data = true
    level                  = "ALL"
  }

  tags = {
    Name        = "${var.environment}-dms-control-state-machine"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# CloudWatch Log Group for Step Functions
resource "aws_cloudwatch_log_group" "step_functions_logs" {
  name              = "/aws/states/${var.environment}-dms-control"
  retention_in_days = 14

  tags = {
    Name        = "${var.environment}-step-functions-logs"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# SNS Topic Subscription - Step Functions (triggered by Control SNS Topic)
resource "aws_sns_topic_subscription" "step_functions" {
  topic_arn = aws_sns_topic.control.arn
  protocol  = "lambda"
  endpoint  = aws_lambda_function.sns_to_step_functions.arn
}

# Lambda Function - SNS to Step Functions Bridge
resource "aws_lambda_function" "sns_to_step_functions" {
  filename      = "${path.module}/sns_bridge.zip"
  function_name = "${var.environment}-sns-to-step-functions"
  role          = aws_iam_role.sns_bridge_execution.arn
  handler       = "index.handler"
  runtime       = "python3.11"
  timeout       = 30

  environment {
    variables = {
      STATE_MACHINE_ARN    = aws_sfn_state_machine.dms_control.arn
      HIGH_LOAD_ALARM_NAME = aws_cloudwatch_metric_alarm.high_load.alarm_name
      LOW_LOAD_ALARM_NAME  = aws_cloudwatch_metric_alarm.low_load.alarm_name
    }
  }

  tags = {
    Name        = "${var.environment}-sns-bridge"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Lambda Permission for SNS to invoke bridge function
resource "aws_lambda_permission" "sns_invoke_bridge" {
  statement_id  = "AllowExecutionFromSNS"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.sns_to_step_functions.function_name
  principal     = "sns.amazonaws.com"
  source_arn    = aws_sns_topic.control.arn
}

# Create the SNS bridge Lambda deployment package inline
resource "null_resource" "sns_bridge_package" {
  triggers = {
    always_run = timestamp()
  }

  provisioner "local-exec" {
    command     = <<-EOT
      mkdir -p ${path.module}/temp_sns_bridge
      cat > ${path.module}/temp_sns_bridge/index.py << 'EOF'
import json
import boto3
import os

sfn_client = boto3.client('stepfunctions')
STATE_MACHINE_ARN = os.environ['STATE_MACHINE_ARN']
HIGH_LOAD_ALARM_NAME = os.environ['HIGH_LOAD_ALARM_NAME']
LOW_LOAD_ALARM_NAME = os.environ['LOW_LOAD_ALARM_NAME']

def handler(event, context):
    """Bridge function to parse SNS alarm and trigger Step Functions"""
    for record in event['Records']:
        sns_message = json.loads(record['Sns']['Message'])
        alarm_name = sns_message.get('AlarmName', '')
        
        # Determine action based on alarm
        if alarm_name == HIGH_LOAD_ALARM_NAME:
            action = 'stop'
        elif alarm_name == LOW_LOAD_ALARM_NAME:
            action = 'start'
        else:
            print(f'Unknown alarm: {alarm_name}')
            continue
        
        # Prepare input for Step Functions
        sfn_input = {
            'action': action,
            'source': 'CloudWatch-Alarm',
            'alarmName': alarm_name,
            'timestamp': sns_message.get('StateChangeTime', ''),
            'metricValue': sns_message.get('NewStateValue', ''),
            'threshold': sns_message.get('Trigger', {}).get('Threshold', 0)
        }
        
        # Start Step Functions execution
        response = sfn_client.start_execution(
            stateMachineArn=STATE_MACHINE_ARN,
            input=json.dumps(sfn_input)
        )
        
        print(f'Started execution: {response["executionArn"]}')
    
    return {'statusCode': 200}
EOF
      cd ${path.module}/temp_sns_bridge && zip -r ../sns_bridge.zip .
      rm -rf ${path.module}/temp_sns_bridge
    EOT
    interpreter = ["bash", "-c"]
  }
}

# ============================================================================
# IAM ROLES AND POLICIES (LEAST-PRIVILEGE)
# ============================================================================

# IAM Role - DMS Replication Instance
resource "aws_iam_role" "dms_vpc_role" {
  name = "${var.environment}-dms-vpc-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "dms.amazonaws.com"
        }
      }
    ]
  })

  tags = {
    Name        = "${var.environment}-dms-vpc-role"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Attach AWS managed policy for DMS VPC management
resource "aws_iam_role_policy_attachment" "dms_vpc_policy" {
  role       = aws_iam_role.dms_vpc_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonDMSVPCManagementRole"
}

# IAM Role - DMS CloudWatch Logs
resource "aws_iam_role" "dms_cloudwatch_logs_role" {
  name = "${var.environment}-dms-cloudwatch-logs-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "dms.amazonaws.com"
        }
      }
    ]
  })

  tags = {
    Name        = "${var.environment}-dms-cloudwatch-logs-role"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Attach AWS managed policy for DMS CloudWatch Logs
resource "aws_iam_role_policy_attachment" "dms_cloudwatch_logs_policy" {
  role       = aws_iam_role.dms_cloudwatch_logs_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonDMSCloudWatchLogsRole"
}

# IAM Role - Lambda Execution (DMS Controller)
resource "aws_iam_role" "lambda_execution" {
  name = "${var.environment}-dms-controller-lambda-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "lambda.amazonaws.com"
        }
      }
    ]
  })

  tags = {
    Name        = "${var.environment}-lambda-execution-role"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# IAM Policy - Lambda DMS Operations (Least-Privilege)
resource "aws_iam_policy" "lambda_dms_policy" {
  name        = "${var.environment}-lambda-dms-policy"
  description = "Least-privilege policy for Lambda to control DMS tasks"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "dms:StartReplicationTask",
          "dms:StopReplicationTask",
          "dms:DescribeReplicationTasks"
        ]
        Resource = aws_dms_replication_task.main.replication_task_arn
      }
    ]
  })

  tags = {
    Name        = "${var.environment}-lambda-dms-policy"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Attach DMS policy to Lambda role
resource "aws_iam_role_policy_attachment" "lambda_dms_policy" {
  role       = aws_iam_role.lambda_execution.name
  policy_arn = aws_iam_policy.lambda_dms_policy.arn
}

# Attach basic Lambda execution policy for CloudWatch Logs
resource "aws_iam_role_policy_attachment" "lambda_basic_execution" {
  role       = aws_iam_role.lambda_execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

# IAM Role - Step Functions Execution
resource "aws_iam_role" "step_functions_execution" {
  name = "${var.environment}-step-functions-execution-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "states.amazonaws.com"
        }
      }
    ]
  })

  tags = {
    Name        = "${var.environment}-step-functions-execution-role"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# IAM Policy - Step Functions Operations (Least-Privilege)
resource "aws_iam_policy" "step_functions_policy" {
  name        = "${var.environment}-step-functions-policy"
  description = "Least-privilege policy for Step Functions to invoke Lambda and publish to SNS"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "lambda:InvokeFunction"
        ]
        Resource = aws_lambda_function.dms_controller.arn
      },
      {
        Effect = "Allow"
        Action = [
          "sns:Publish"
        ]
        Resource = aws_sns_topic.admin_alert.arn
      },
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogDelivery",
          "logs:GetLogDelivery",
          "logs:UpdateLogDelivery",
          "logs:DeleteLogDelivery",
          "logs:ListLogDeliveries",
          "logs:PutResourcePolicy",
          "logs:DescribeResourcePolicies",
          "logs:DescribeLogGroups"
        ]
        Resource = "*"
      }
    ]
  })

  tags = {
    Name        = "${var.environment}-step-functions-policy"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Attach Step Functions policy
resource "aws_iam_role_policy_attachment" "step_functions_policy" {
  role       = aws_iam_role.step_functions_execution.name
  policy_arn = aws_iam_policy.step_functions_policy.arn
}

# IAM Role - SNS to Step Functions Bridge Lambda
resource "aws_iam_role" "sns_bridge_execution" {
  name = "${var.environment}-sns-bridge-lambda-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "lambda.amazonaws.com"
        }
      }
    ]
  })

  tags = {
    Name        = "${var.environment}-sns-bridge-lambda-role"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# IAM Policy - SNS Bridge Lambda (Least-Privilege)
resource "aws_iam_policy" "sns_bridge_policy" {
  name        = "${var.environment}-sns-bridge-policy"
  description = "Least-privilege policy for SNS bridge Lambda to start Step Functions executions"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "states:StartExecution"
        ]
        Resource = aws_sfn_state_machine.dms_control.arn
      }
    ]
  })

  tags = {
    Name        = "${var.environment}-sns-bridge-policy"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Attach SNS bridge policy
resource "aws_iam_role_policy_attachment" "sns_bridge_policy" {
  role       = aws_iam_role.sns_bridge_execution.name
  policy_arn = aws_iam_policy.sns_bridge_policy.arn
}

# Attach basic Lambda execution policy for SNS bridge
resource "aws_iam_role_policy_attachment" "sns_bridge_basic_execution" {
  role       = aws_iam_role.sns_bridge_execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

# IAM User - Monitoring Agent (for on-premises metric publishing)
resource "aws_iam_user" "monitoring_agent" {
  name = "${var.environment}-monitoring-agent"

  tags = {
    Name        = "${var.environment}-monitoring-agent"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# IAM Policy - Monitoring Agent CloudWatch (Least-Privilege)
resource "aws_iam_policy" "monitoring_agent_policy" {
  name        = "${var.environment}-monitoring-agent-policy"
  description = "Least-privilege policy for monitoring agent to publish CloudWatch metrics"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "cloudwatch:PutMetricData"
        ]
        Resource = "*"
        Condition = {
          StringEquals = {
            "cloudwatch:namespace" = "Custom/OnPremDB"
          }
        }
      }
    ]
  })

  tags = {
    Name        = "${var.environment}-monitoring-agent-policy"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Attach monitoring agent policy
resource "aws_iam_user_policy_attachment" "monitoring_agent_policy" {
  user       = aws_iam_user.monitoring_agent.name
  policy_arn = aws_iam_policy.monitoring_agent_policy.arn
}

# Create access key for monitoring agent
resource "aws_iam_access_key" "monitoring_agent" {
  user = aws_iam_user.monitoring_agent.name
}

# Store monitoring agent credentials in AWS Secrets Manager
resource "aws_secretsmanager_secret" "monitoring_agent_credentials" {
  name        = "${var.environment}/monitoring-agent/credentials"
  description = "AWS credentials for on-premises monitoring agent"

  tags = {
    Name        = "${var.environment}-monitoring-agent-credentials"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

resource "aws_secretsmanager_secret_version" "monitoring_agent_credentials" {
  secret_id = aws_secretsmanager_secret.monitoring_agent_credentials.id
  secret_string = jsonencode({
    access_key_id     = aws_iam_access_key.monitoring_agent.id
    secret_access_key = aws_iam_access_key.monitoring_agent.secret
    region            = var.aws_region
  })
}
