# Terraform outputs for AWS DMS Load-Aware Migration

# ============================================================================
# NETWORKING OUTPUTS
# ============================================================================

output "vpc_id" {
  description = "ID of the VPC"
  value       = aws_vpc.main.id
}

output "public_subnet_id" {
  description = "ID of the public subnet"
  value       = aws_subnet.public.id
}

output "private_subnet_id" {
  description = "ID of the private subnet"
  value       = aws_subnet.private.id
}

output "vpn_connection_id" {
  description = "ID of the VPN connection"
  value       = aws_vpn_connection.main.id
}

output "vpn_connection_tunnel1_address" {
  description = "Public IP address of VPN tunnel 1"
  value       = aws_vpn_connection.main.tunnel1_address
}

output "vpn_connection_tunnel2_address" {
  description = "Public IP address of VPN tunnel 2"
  value       = aws_vpn_connection.main.tunnel2_address
}

output "vpn_connection_tunnel1_preshared_key" {
  description = "Pre-shared key for VPN tunnel 1"
  value       = aws_vpn_connection.main.tunnel1_preshared_key
  sensitive   = true
}

output "vpn_connection_tunnel2_preshared_key" {
  description = "Pre-shared key for VPN tunnel 2"
  value       = aws_vpn_connection.main.tunnel2_preshared_key
  sensitive   = true
}

# ============================================================================
# DMS OUTPUTS
# ============================================================================

output "dms_replication_instance_arn" {
  description = "ARN of the DMS replication instance"
  value       = aws_dms_replication_instance.main.replication_instance_arn
}

output "dms_replication_task_arn" {
  description = "ARN of the DMS replication task"
  value       = aws_dms_replication_task.main.replication_task_arn
}

output "dms_source_endpoint_arn" {
  description = "ARN of the DMS source endpoint"
  value       = aws_dms_endpoint.source.endpoint_arn
}

output "dms_target_endpoint_arn" {
  description = "ARN of the DMS target endpoint"
  value       = aws_dms_endpoint.target.endpoint_arn
}

# ============================================================================
# MONITORING AND ORCHESTRATION OUTPUTS
# ============================================================================

output "control_sns_topic_arn" {
  description = "ARN of the Control SNS Topic"
  value       = aws_sns_topic.control.arn
}

output "admin_alert_sns_topic_arn" {
  description = "ARN of the Admin Alert SNS Topic"
  value       = aws_sns_topic.admin_alert.arn
}

output "high_load_alarm_name" {
  description = "Name of the high load CloudWatch alarm"
  value       = aws_cloudwatch_metric_alarm.high_load.alarm_name
}

output "low_load_alarm_name" {
  description = "Name of the low load CloudWatch alarm"
  value       = aws_cloudwatch_metric_alarm.low_load.alarm_name
}

output "lambda_function_arn" {
  description = "ARN of the DMS Controller Lambda function"
  value       = aws_lambda_function.dms_controller.arn
}

output "lambda_function_name" {
  description = "Name of the DMS Controller Lambda function"
  value       = aws_lambda_function.dms_controller.function_name
}

output "state_machine_arn" {
  description = "ARN of the Step Functions state machine"
  value       = aws_sfn_state_machine.dms_control.arn
}

output "state_machine_name" {
  description = "Name of the Step Functions state machine"
  value       = aws_sfn_state_machine.dms_control.name
}

# ============================================================================
# IAM OUTPUTS
# ============================================================================

output "dms_vpc_role_arn" {
  description = "ARN of the DMS VPC management role"
  value       = aws_iam_role.dms_vpc_role.arn
}

output "lambda_execution_role_arn" {
  description = "ARN of the Lambda execution role"
  value       = aws_iam_role.lambda_execution.arn
}

output "step_functions_execution_role_arn" {
  description = "ARN of the Step Functions execution role"
  value       = aws_iam_role.step_functions_execution.arn
}

output "monitoring_agent_user_name" {
  description = "Name of the monitoring agent IAM user"
  value       = aws_iam_user.monitoring_agent.name
}

output "monitoring_agent_access_key_id" {
  description = "Access key ID for monitoring agent"
  value       = aws_iam_access_key.monitoring_agent.id
  sensitive   = true
}

output "monitoring_agent_secret_access_key" {
  description = "Secret access key for monitoring agent"
  value       = aws_iam_access_key.monitoring_agent.secret
  sensitive   = true
}

output "monitoring_agent_credentials_secret_arn" {
  description = "ARN of the Secrets Manager secret containing monitoring agent credentials"
  value       = aws_secretsmanager_secret.monitoring_agent_credentials.arn
}
