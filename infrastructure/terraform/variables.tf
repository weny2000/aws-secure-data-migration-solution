# Terraform variables for AWS DMS Load-Aware Migration

variable "aws_region" {
  description = "AWS region for resource deployment"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Environment name (e.g., dev, staging, production)"
  type        = string
  default     = "dev"
}

# Networking variables
variable "vpc_cidr" {
  description = "CIDR block for VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "public_subnet_cidr" {
  description = "CIDR block for public subnet"
  type        = string
  default     = "10.0.1.0/24"
}

variable "private_subnet_cidr" {
  description = "CIDR block for private subnet"
  type        = string
  default     = "10.0.2.0/24"
}

variable "availability_zone" {
  description = "Availability zone for subnets"
  type        = string
  default     = "us-east-1a"
}

variable "customer_gateway_ip" {
  description = "Public IP address of on-premises VPN endpoint"
  type        = string
}

variable "customer_gateway_bgp_asn" {
  description = "BGP ASN for customer gateway"
  type        = number
  default     = 65000
}

variable "onprem_cidr" {
  description = "CIDR block of on-premises network"
  type        = string
}

# DMS variables
variable "dms_instance_class" {
  description = "Instance class for DMS replication instance"
  type        = string
  default     = "dms.t3.medium"
}

variable "dms_allocated_storage" {
  description = "Allocated storage in GB for DMS replication instance"
  type        = number
  default     = 100
}

variable "dms_engine_version" {
  description = "DMS engine version"
  type        = string
  default     = "3.5.2"
}

variable "source_db_engine" {
  description = "Source database engine (e.g., postgres, mysql, oracle)"
  type        = string
}

variable "source_db_host" {
  description = "Hostname or IP address of source database"
  type        = string
}

variable "source_db_port" {
  description = "Port number of source database"
  type        = number
}

variable "source_db_name" {
  description = "Database name on source"
  type        = string
}

variable "source_db_username" {
  description = "Username for source database connection"
  type        = string
  sensitive   = true
}

variable "source_db_password" {
  description = "Password for source database connection"
  type        = string
  sensitive   = true
}

variable "target_db_engine" {
  description = "Target database engine (e.g., postgres, mysql, aurora-postgresql)"
  type        = string
}

variable "target_db_host" {
  description = "Hostname of target RDS/Aurora database"
  type        = string
}

variable "target_db_port" {
  description = "Port number of target database"
  type        = number
}

variable "target_db_name" {
  description = "Database name on target"
  type        = string
}

variable "target_db_username" {
  description = "Username for target database connection"
  type        = string
  sensitive   = true
}

variable "target_db_password" {
  description = "Password for target database connection"
  type        = string
  sensitive   = true
}

variable "dms_table_mappings" {
  description = "JSON string for DMS table mappings (selection rules)"
  type        = string
  default     = <<EOF
{
  "rules": [
    {
      "rule-type": "selection",
      "rule-id": "1",
      "rule-name": "1",
      "object-locator": {
        "schema-name": "%",
        "table-name": "%"
      },
      "rule-action": "include"
    }
  ]
}
EOF
}

# Monitoring and orchestration variables
variable "high_load_threshold" {
  description = "Threshold for high load alarm (number of active connections)"
  type        = number
  default     = 140
}

variable "low_load_threshold" {
  description = "Threshold for low load alarm (number of active connections)"
  type        = number
  default     = 50
}

variable "high_load_evaluation_periods" {
  description = "Number of evaluation periods for high load alarm"
  type        = number
  default     = 2
}

variable "low_load_evaluation_periods" {
  description = "Number of evaluation periods for low load alarm"
  type        = number
  default     = 3
}

variable "alarm_period" {
  description = "Period in seconds for CloudWatch alarm evaluation"
  type        = number
  default     = 60
}

variable "admin_email" {
  description = "Email address for admin alert notifications"
  type        = string
}

variable "lambda_runtime" {
  description = "Runtime for Lambda function"
  type        = string
  default     = "python3.11"
}

variable "lambda_timeout" {
  description = "Timeout in seconds for Lambda function"
  type        = number
  default     = 60
}

variable "lambda_memory_size" {
  description = "Memory size in MB for Lambda function"
  type        = number
  default     = 256
}

# Additional variables will be added in subsequent tasks
