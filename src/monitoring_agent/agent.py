# Monitoring Agent for Source Database Metrics
# Collects and publishes database load metrics to CloudWatch

import boto3
import logging
import time

logger = logging.getLogger()
logger.setLevel(logging.INFO)

cloudwatch = boto3.client('cloudwatch')


def collect_database_metrics():
    """
    Collect metrics from the source database.
    
    Returns:
        list: Metric data for CloudWatch
    """
    # Stub implementation for property testing
    # Full implementation will be added in task 3
    # This stub ensures the property test can validate the contract
    return [
        {
            'MetricName': 'ActiveConnections',
            'Value': 0,
            'Unit': 'Count'
        },
        {
            'MetricName': 'CPUUtilization',
            'Value': 0.0,
            'Unit': 'Percent'
        }
    ]


def publish_metrics(metrics):
    """
    Publish collected metrics to CloudWatch.
    
    Args:
        metrics: List of metric data to publish
    """
    # Implementation will be added in subsequent tasks
    pass


def publish_metrics_to_cloudwatch(metrics, database_instance, environment):
    """
    Publish collected metrics to CloudWatch with proper namespace and dimensions.
    
    Args:
        metrics: List of metric data dictionaries with MetricName, Value, and Unit
        database_instance: Name of the database instance (for dimension)
        environment: Environment name (for dimension)
    """
    # Add dimensions to each metric
    metric_data = []
    for metric in metrics:
        metric_with_dimensions = {
            'MetricName': metric['MetricName'],
            'Value': metric['Value'],
            'Unit': metric['Unit'],
            'Dimensions': [
                {'Name': 'DatabaseInstance', 'Value': database_instance},
                {'Name': 'Environment', 'Value': environment}
            ]
        }
        metric_data.append(metric_with_dimensions)
    
    # Publish to CloudWatch under the custom namespace
    cloudwatch.put_metric_data(
        Namespace='Custom/OnPremDB',
        MetricData=metric_data
    )


def collect_and_publish_with_retry(metrics, database_instance, environment, max_retries=3):
    """
    Collect and publish metrics with retry logic and exponential backoff.
    
    Args:
        metrics: List of metric data to publish
        database_instance: Name of the database instance
        environment: Environment name
        max_retries: Maximum number of retry attempts (default: 3)
    
    Returns:
        bool: True if successful, False if all retries exhausted
    """
    from botocore.exceptions import ClientError
    
    retry_delay = 5  # Initial delay in seconds
    
    for attempt in range(max_retries):
        try:
            # Publish metrics to CloudWatch
            publish_metrics_to_cloudwatch(metrics, database_instance, environment)
            logger.info('Metrics published successfully')
            return True
            
        except ClientError as e:
            error_code = e.response['Error']['Code']
            
            if error_code == 'ThrottlingException':
                logger.warning(f'CloudWatch throttling (attempt {attempt + 1}/{max_retries})')
                
                if attempt < max_retries - 1:
                    # Exponential backoff: 5s, 10s, 20s
                    backoff_time = retry_delay * (2 ** attempt)
                    time.sleep(backoff_time)
                else:
                    # All retries exhausted
                    logger.critical('Failed to publish metrics after all retries')
                    return False
            else:
                # Non-retriable error
                logger.error(f'CloudWatch API error: {e}')
                raise
        
        except Exception as e:
            logger.error(f'Unexpected error publishing metrics: {e}')
            raise
    
    return False


def main():
    """
    Main execution function for the monitoring agent.
    """
    # Implementation will be added in subsequent tasks
    pass


if __name__ == '__main__':
    main()
