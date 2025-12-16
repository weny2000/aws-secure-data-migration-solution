# DMS Controller Lambda Function
# This Lambda function controls DMS replication tasks based on load conditions

import boto3
import os
import logging
from botocore.exceptions import ClientError

logger = logging.getLogger()
logger.setLevel(logging.INFO)

dms_client = boto3.client('dms')


class ResourceNotFoundException(Exception):
    """Exception raised when DMS resource is not found"""
    pass


class InvalidResourceStateException(Exception):
    """Exception raised when DMS resource is in invalid state for operation"""
    pass


class ResourceInUseException(Exception):
    """Exception raised when DMS resource is in use"""
    pass


def lambda_handler(event, context):
    """
    Main Lambda handler for DMS task control operations.
    
    Args:
        event: Event data containing 'action' field ('start' or 'stop')
        context: Lambda context object
        
    Returns:
        dict: Status response with operation result
    """
    try:
        action = event.get('action')
        if not action or action not in ['start', 'stop']:
            raise ValueError(f'Invalid action: {action}')
        
        task_arn = os.environ.get('DMS_TASK_ARN')
        if not task_arn:
            raise ValueError('DMS_TASK_ARN environment variable not set')
        
        # Get current task state
        response = dms_client.describe_replication_tasks(
            Filters=[{'Name': 'replication-task-arn', 'Values': [task_arn]}]
        )
        
        if not response['ReplicationTasks']:
            raise ResourceNotFoundException(f'Task not found: {task_arn}')
        
        current_state = response['ReplicationTasks'][0]['Status']
        logger.info(f'Current task state: {current_state}, requested action: {action}')
        
        # Idempotent handling
        if action == 'start' and current_state == 'running':
            logger.info('Task is already running, returning success')
            return {
                'statusCode': 200,
                'status': 'already_running',
                'message': 'Task is already running'
            }
        elif action == 'stop' and current_state == 'stopped':
            logger.info('Task is already stopped, returning success')
            return {
                'statusCode': 200,
                'status': 'already_stopped',
                'message': 'Task is already stopped'
            }
        
        # Execute operation
        if action == 'start':
            dms_client.start_replication_task(
                ReplicationTaskArn=task_arn,
                StartReplicationTaskType='resume-processing'
            )
            logger.info('Task started successfully')
            return {'statusCode': 200, 'status': 'started', 'message': 'Task started successfully'}
        else:  # action == 'stop'
            dms_client.stop_replication_task(ReplicationTaskArn=task_arn)
            logger.info('Task stopped successfully')
            return {'statusCode': 200, 'status': 'stopped', 'message': 'Task stopped successfully'}
            
    except ClientError as e:
        error_code = e.response['Error']['Code']
        error_message = e.response['Error'].get('Message', str(e))
        
        # Transient errors - propagate for Step Functions retry
        if error_code in ['InvalidResourceStateFault', 'InvalidResourceStateException']:
            logger.warning(
                f'Transient error detected - InvalidResourceStateException. '
                f'Error code: {error_code}, Message: {error_message}. '
                f'This error will be propagated for Step Functions retry logic.'
            )
            raise InvalidResourceStateException(error_message)
        elif error_code in ['ResourceInUseFault', 'ResourceInUseException']:
            logger.warning(
                f'Transient error detected - ResourceInUseException. '
                f'Error code: {error_code}, Message: {error_message}. '
                f'This error will be propagated for Step Functions retry logic.'
            )
            raise ResourceInUseException(error_message)
        elif error_code == 'ResourceNotFoundFault':
            logger.error(
                f'Permanent error detected - ResourceNotFoundException. '
                f'Error code: {error_code}, Message: {error_message}. '
                f'This error cannot be retried.'
            )
            raise ResourceNotFoundException(error_message)
        else:
            # Other errors
            logger.error(
                f'Unexpected error detected. '
                f'Error code: {error_code}, Message: {error_message}. '
                f'This error will be propagated.'
            )
            raise
    except (ValueError, ResourceNotFoundException) as e:
        # Permanent errors
        logger.error(f'Permanent error: {str(e)}')
        raise
    except Exception as e:
        # Unexpected errors
        logger.error(f'Unexpected error: {str(e)}')
        raise
