# Unit tests for DMS Controller Lambda function

import pytest
import os
from unittest.mock import Mock, patch, MagicMock
from hypothesis import given, strategies as st, settings
from botocore.exceptions import ClientError

# Import the handler module
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'lambda', 'dms_controller'))
from handler import lambda_handler, InvalidResourceStateException, ResourceInUseException, ResourceNotFoundException


class TestDMSController:
    """Test suite for DMS Controller Lambda function"""
    
    @patch.dict(os.environ, {'DMS_TASK_ARN': 'arn:aws:dms:us-east-1:123456789012:task:TEST123'})
    @patch('handler.dms_client')
    def test_valid_start_action(self, mock_dms_client):
        """Test that valid 'start' action is processed correctly"""
        # Mock the describe_replication_tasks response
        mock_dms_client.describe_replication_tasks.return_value = {
            'ReplicationTasks': [{
                'ReplicationTaskArn': 'arn:aws:dms:us-east-1:123456789012:task:TEST123',
                'Status': 'stopped'
            }]
        }
        
        event = {'action': 'start'}
        context = Mock()
        
        result = lambda_handler(event, context)
        
        assert result['statusCode'] == 200
        assert result['status'] == 'started'
        mock_dms_client.start_replication_task.assert_called_once_with(
            ReplicationTaskArn='arn:aws:dms:us-east-1:123456789012:task:TEST123',
            StartReplicationTaskType='resume-processing'
        )
    
    @patch.dict(os.environ, {'DMS_TASK_ARN': 'arn:aws:dms:us-east-1:123456789012:task:TEST123'})
    @patch('handler.dms_client')
    def test_valid_stop_action(self, mock_dms_client):
        """Test that valid 'stop' action is processed correctly"""
        # Mock the describe_replication_tasks response
        mock_dms_client.describe_replication_tasks.return_value = {
            'ReplicationTasks': [{
                'ReplicationTaskArn': 'arn:aws:dms:us-east-1:123456789012:task:TEST123',
                'Status': 'running'
            }]
        }
        
        event = {'action': 'stop'}
        context = Mock()
        
        result = lambda_handler(event, context)
        
        assert result['statusCode'] == 200
        assert result['status'] == 'stopped'
        mock_dms_client.stop_replication_task.assert_called_once_with(
            ReplicationTaskArn='arn:aws:dms:us-east-1:123456789012:task:TEST123'
        )
    
    @patch.dict(os.environ, {'DMS_TASK_ARN': 'arn:aws:dms:us-east-1:123456789012:task:TEST123'})
    @patch('handler.dms_client')
    def test_invalid_action_none(self, mock_dms_client):
        """Test that missing action raises ValueError"""
        event = {}
        context = Mock()
        
        with pytest.raises(ValueError) as exc_info:
            lambda_handler(event, context)
        
        assert 'Invalid action' in str(exc_info.value)
    
    @patch.dict(os.environ, {'DMS_TASK_ARN': 'arn:aws:dms:us-east-1:123456789012:task:TEST123'})
    @patch('handler.dms_client')
    def test_invalid_action_wrong_value(self, mock_dms_client):
        """Test that invalid action value raises ValueError"""
        event = {'action': 'pause'}
        context = Mock()
        
        with pytest.raises(ValueError) as exc_info:
            lambda_handler(event, context)
        
        assert 'Invalid action: pause' in str(exc_info.value)
    
    @patch.dict(os.environ, {'DMS_TASK_ARN': 'arn:aws:dms:us-east-1:123456789012:task:TEST123'})
    @patch('handler.dms_client')
    def test_invalid_action_empty_string(self, mock_dms_client):
        """Test that empty string action raises ValueError"""
        event = {'action': ''}
        context = Mock()
        
        with pytest.raises(ValueError) as exc_info:
            lambda_handler(event, context)
        
        assert 'Invalid action' in str(exc_info.value)
    
    @patch.dict(os.environ, {'DMS_TASK_ARN': 'arn:aws:dms:us-east-1:123456789012:task:TEST123'})
    @patch('handler.dms_client')
    def test_idempotent_start_on_running_task(self, mock_dms_client):
        """Test that starting an already running task returns success without error"""
        mock_dms_client.describe_replication_tasks.return_value = {
            'ReplicationTasks': [{
                'ReplicationTaskArn': 'arn:aws:dms:us-east-1:123456789012:task:TEST123',
                'Status': 'running'
            }]
        }
        
        event = {'action': 'start'}
        context = Mock()
        
        result = lambda_handler(event, context)
        
        assert result['statusCode'] == 200
        assert result['status'] == 'already_running'
        assert 'already running' in result['message'].lower()
        # Verify that start_replication_task was NOT called (idempotent)
        mock_dms_client.start_replication_task.assert_not_called()
    
    @patch.dict(os.environ, {'DMS_TASK_ARN': 'arn:aws:dms:us-east-1:123456789012:task:TEST123'})
    @patch('handler.dms_client')
    def test_idempotent_stop_on_stopped_task(self, mock_dms_client):
        """Test that stopping an already stopped task returns success without error"""
        mock_dms_client.describe_replication_tasks.return_value = {
            'ReplicationTasks': [{
                'ReplicationTaskArn': 'arn:aws:dms:us-east-1:123456789012:task:TEST123',
                'Status': 'stopped'
            }]
        }
        
        event = {'action': 'stop'}
        context = Mock()
        
        result = lambda_handler(event, context)
        
        assert result['statusCode'] == 200
        assert result['status'] == 'already_stopped'
        assert 'already stopped' in result['message'].lower()
        # Verify that stop_replication_task was NOT called (idempotent)
        mock_dms_client.stop_replication_task.assert_not_called()
    
    @patch.dict(os.environ, {'DMS_TASK_ARN': 'arn:aws:dms:us-east-1:123456789012:task:TEST123'})
    @patch('handler.dms_client')
    def test_resource_not_found_error(self, mock_dms_client):
        """Test that ResourceNotFoundException is raised when task is not found"""
        # Mock empty response (task not found)
        mock_dms_client.describe_replication_tasks.return_value = {
            'ReplicationTasks': []
        }
        
        event = {'action': 'start'}
        context = Mock()
        
        with pytest.raises(ResourceNotFoundException) as exc_info:
            lambda_handler(event, context)
        
        assert 'Task not found' in str(exc_info.value)
    
    @patch.dict(os.environ, {'DMS_TASK_ARN': 'arn:aws:dms:us-east-1:123456789012:task:TEST123'})
    @patch('handler.dms_client')
    def test_resource_not_found_from_api(self, mock_dms_client):
        """Test that ResourceNotFoundException is raised when DMS API returns ResourceNotFoundFault"""
        mock_dms_client.describe_replication_tasks.return_value = {
            'ReplicationTasks': [{
                'ReplicationTaskArn': 'arn:aws:dms:us-east-1:123456789012:task:TEST123',
                'Status': 'stopped'
            }]
        }
        
        # Mock ClientError with ResourceNotFoundFault
        error_response = {
            'Error': {
                'Code': 'ResourceNotFoundFault',
                'Message': 'Replication task not found'
            }
        }
        mock_dms_client.start_replication_task.side_effect = ClientError(error_response, 'StartReplicationTask')
        
        event = {'action': 'start'}
        context = Mock()
        
        with pytest.raises(ResourceNotFoundException):
            lambda_handler(event, context)
    
    @patch.dict(os.environ, {'DMS_TASK_ARN': 'arn:aws:dms:us-east-1:123456789012:task:TEST123'})
    @patch('handler.dms_client')
    def test_invalid_resource_state_exception_propagation(self, mock_dms_client):
        """Test that InvalidResourceStateException is propagated for Step Functions retry"""
        mock_dms_client.describe_replication_tasks.return_value = {
            'ReplicationTasks': [{
                'ReplicationTaskArn': 'arn:aws:dms:us-east-1:123456789012:task:TEST123',
                'Status': 'stopped'
            }]
        }
        
        # Mock ClientError with InvalidResourceStateFault
        error_response = {
            'Error': {
                'Code': 'InvalidResourceStateFault',
                'Message': 'Task is in transitional state'
            }
        }
        mock_dms_client.start_replication_task.side_effect = ClientError(error_response, 'StartReplicationTask')
        
        event = {'action': 'start'}
        context = Mock()
        
        with pytest.raises(InvalidResourceStateException):
            lambda_handler(event, context)
    
    @patch.dict(os.environ, {'DMS_TASK_ARN': 'arn:aws:dms:us-east-1:123456789012:task:TEST123'})
    @patch('handler.dms_client')
    def test_resource_in_use_exception_propagation(self, mock_dms_client):
        """Test that ResourceInUseException is propagated for Step Functions retry"""
        mock_dms_client.describe_replication_tasks.return_value = {
            'ReplicationTasks': [{
                'ReplicationTaskArn': 'arn:aws:dms:us-east-1:123456789012:task:TEST123',
                'Status': 'running'
            }]
        }
        
        # Mock ClientError with ResourceInUseFault
        error_response = {
            'Error': {
                'Code': 'ResourceInUseFault',
                'Message': 'Resource is currently in use'
            }
        }
        mock_dms_client.stop_replication_task.side_effect = ClientError(error_response, 'StopReplicationTask')
        
        event = {'action': 'stop'}
        context = Mock()
        
        with pytest.raises(ResourceInUseException):
            lambda_handler(event, context)
    
    @patch.dict(os.environ, {})
    @patch('handler.dms_client')
    def test_missing_environment_variable(self, mock_dms_client):
        """Test that ValueError is raised when DMS_TASK_ARN environment variable is not set"""
        event = {'action': 'start'}
        context = Mock()
        
        with pytest.raises(ValueError) as exc_info:
            lambda_handler(event, context)
        
        assert 'DMS_TASK_ARN environment variable not set' in str(exc_info.value)


class TestDMSControllerIdempotency:
    """Property-based tests for DMS Controller idempotency"""
    
    # Feature: aws-dms-load-aware-migration, Property 2: DMS Controller idempotent operation handling
    @given(
        action=st.sampled_from(['start', 'stop']),
        task_state=st.sampled_from(['running', 'stopped', 'starting', 'stopping', 'ready', 'failed'])
    )
    @settings(max_examples=100)
    @patch.dict(os.environ, {'DMS_TASK_ARN': 'arn:aws:dms:us-east-1:123456789012:task:TEST123'})
    @patch('handler.dms_client')
    def test_idempotent_operation_handling(self, mock_dms_client, action, task_state):
        """
        Property Test: DMS Controller idempotent operation handling
        
        **Validates: Requirements 8.1, 8.2**
        
        For any DMS task in a given state (running or stopped), when the DMS Controller 
        receives a control request that would transition the task to its current state 
        (start on running, stop on stopped), the controller should acknowledge the 
        request without error and maintain the current state.
        
        This test verifies that:
        1. Starting an already running task returns success without error
        2. Stopping an already stopped task returns success without error
        3. The operation is truly idempotent (no state changes or errors)
        """
        # Mock the describe_replication_tasks response
        mock_dms_client.describe_replication_tasks.return_value = {
            'ReplicationTasks': [{
                'ReplicationTaskArn': 'arn:aws:dms:us-east-1:123456789012:task:TEST123',
                'Status': task_state
            }]
        }
        
        # Create event
        event = {'action': action}
        context = Mock()
        
        # Test idempotent cases
        if action == 'start' and task_state == 'running':
            # Starting an already running task should succeed without calling start API
            result = lambda_handler(event, context)
            
            assert result['statusCode'] == 200
            assert result['status'] == 'already_running'
            assert 'already running' in result['message'].lower()
            
            # Verify start_replication_task was NOT called (idempotent)
            mock_dms_client.start_replication_task.assert_not_called()
            
        elif action == 'stop' and task_state == 'stopped':
            # Stopping an already stopped task should succeed without calling stop API
            result = lambda_handler(event, context)
            
            assert result['statusCode'] == 200
            assert result['status'] == 'already_stopped'
            assert 'already stopped' in result['message'].lower()
            
            # Verify stop_replication_task was NOT called (idempotent)
            mock_dms_client.stop_replication_task.assert_not_called()
            
        elif action == 'start' and task_state != 'running':
            # Starting a non-running task should call the start API
            result = lambda_handler(event, context)
            
            assert result['statusCode'] == 200
            assert result['status'] == 'started'
            
            # Verify start_replication_task WAS called
            mock_dms_client.start_replication_task.assert_called_once()
            
        elif action == 'stop' and task_state != 'stopped':
            # Stopping a non-stopped task should call the stop API
            result = lambda_handler(event, context)
            
            assert result['statusCode'] == 200
            assert result['status'] == 'stopped'
            
            # Verify stop_replication_task WAS called
            mock_dms_client.stop_replication_task.assert_called_once()


class TestLambdaErrorPropagation:
    """Property-based tests for Lambda error propagation"""
    
    # Feature: aws-dms-load-aware-migration, Property 6: Lambda error propagation for retry logic
    @given(
        action=st.sampled_from(['start', 'stop']),
        error_code=st.sampled_from([
            'InvalidResourceStateFault',
            'InvalidResourceStateException',
            'ResourceInUseFault',
            'ResourceInUseException'
        ]),
        error_message=st.text(min_size=10, max_size=100)
    )
    @settings(max_examples=100)
    @patch.dict(os.environ, {'DMS_TASK_ARN': 'arn:aws:dms:us-east-1:123456789012:task:TEST123'})
    @patch('handler.dms_client')
    def test_transient_error_propagation(self, mock_dms_client, action, error_code, error_message):
        """
        Property Test: Lambda error propagation for retry logic
        
        **Validates: Requirements 4.2**
        
        For any transient DMS API error (InvalidResourceStateException, ResourceInUseException),
        the DMS Controller Lambda should propagate the error with proper error type classification
        so that the Step Functions retry logic can be triggered appropriately.
        
        This test verifies that:
        1. Transient errors are properly classified
        2. Errors are propagated (raised) without being caught
        3. The correct exception type is raised for Step Functions to handle
        """
        # Mock the describe_replication_tasks response
        mock_dms_client.describe_replication_tasks.return_value = {
            'ReplicationTasks': [{
                'ReplicationTaskArn': 'arn:aws:dms:us-east-1:123456789012:task:TEST123',
                'Status': 'stopped' if action == 'start' else 'running'
            }]
        }
        
        # Mock ClientError with transient error code
        error_response = {
            'Error': {
                'Code': error_code,
                'Message': error_message
            }
        }
        
        # Set up the appropriate API call to raise the error
        if action == 'start':
            mock_dms_client.start_replication_task.side_effect = ClientError(error_response, 'StartReplicationTask')
        else:
            mock_dms_client.stop_replication_task.side_effect = ClientError(error_response, 'StopReplicationTask')
        
        # Create event
        event = {'action': action}
        context = Mock()
        
        # Determine expected exception type based on error code
        if error_code in ['InvalidResourceStateFault', 'InvalidResourceStateException']:
            expected_exception = InvalidResourceStateException
        elif error_code in ['ResourceInUseFault', 'ResourceInUseException']:
            expected_exception = ResourceInUseException
        
        # Verify that the error is propagated (raised) without being caught
        with pytest.raises(expected_exception):
            lambda_handler(event, context)
        
        # Verify that the appropriate DMS API was called before the error
        if action == 'start':
            mock_dms_client.start_replication_task.assert_called_once()
        else:
            mock_dms_client.stop_replication_task.assert_called_once()


class TestAdminAlertMessageCompleteness:
    """Property-based tests for admin alert message completeness"""
    
    # Feature: aws-dms-load-aware-migration, Property 5: Admin alert message completeness
    @given(
        component=st.sampled_from(['DMS-Controller', 'Monitoring-Agent', 'Step-Functions']),
        operation=st.sampled_from([
            'start_replication_task',
            'stop_replication_task',
            'describe_replication_tasks',
            'publish_metrics'
        ]),
        task_arn=st.builds(
            lambda region, account, task_id: f'arn:aws:dms:{region}:{account}:task:{task_id}',
            region=st.sampled_from(['us-east-1', 'us-west-2', 'eu-west-1']),
            account=st.text(min_size=12, max_size=12, alphabet='0123456789'),
            task_id=st.text(min_size=8, max_size=32, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd')))
        ),
        error_type=st.sampled_from([
            'InvalidResourceStateException',
            'ResourceInUseException',
            'ResourceNotFoundException',
            'AccessDeniedException',
            'ThrottlingException',
            'InternalServerError'
        ]),
        error_message=st.text(min_size=10, max_size=200),
        retry_attempts=st.integers(min_value=0, max_value=10),
        execution_arn=st.builds(
            lambda region, account, exec_id: f'arn:aws:states:{region}:{account}:execution:{exec_id}',
            region=st.sampled_from(['us-east-1', 'us-west-2', 'eu-west-1']),
            account=st.text(min_size=12, max_size=12, alphabet='0123456789'),
            exec_id=st.text(min_size=16, max_size=64, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters='-'))
        ),
        recommended_action=st.one_of(
            st.none(),
            st.text(min_size=10, max_size=200)
        )
    )
    @settings(max_examples=100)
    def test_admin_alert_message_completeness(
        self,
        component,
        operation,
        task_arn,
        error_type,
        error_message,
        retry_attempts,
        execution_arn,
        recommended_action
    ):
        """
        Property Test: Admin alert message completeness
        
        **Validates: Requirements 5.2, 5.4**
        
        For any DMS control operation failure that exhausts all retries, the generated 
        admin alert message should contain all required troubleshooting fields: severity, 
        component, operation, taskArn, errorType, errorMessage, retryAttempts, timestamp, 
        executionArn, and recommendedAction.
        
        This test verifies that:
        1. All required fields are present in the alert message
        2. Field values are properly set
        3. The message structure is consistent across all error scenarios
        """
        # Import the admin alert generation function
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'lambda', 'dms_controller'))
        from admin_alert import generate_admin_alert_message
        
        # Generate the admin alert message
        alert_message = generate_admin_alert_message(
            component=component,
            operation=operation,
            task_arn=task_arn,
            error_type=error_type,
            error_message=error_message,
            retry_attempts=retry_attempts,
            execution_arn=execution_arn,
            recommended_action=recommended_action
        )
        
        # Property 1: All required fields must be present
        required_fields = {
            'severity',
            'component',
            'operation',
            'taskArn',
            'errorType',
            'errorMessage',
            'retryAttempts',
            'timestamp',
            'executionArn',
            'recommendedAction'
        }
        
        actual_fields = set(alert_message.keys())
        assert required_fields.issubset(actual_fields), \
            f"Missing required fields. Expected {required_fields}, got {actual_fields}"
        
        # Property 2: Field values must match input parameters
        assert alert_message['component'] == component, \
            f"Component mismatch: expected '{component}', got '{alert_message['component']}'"
        assert alert_message['operation'] == operation, \
            f"Operation mismatch: expected '{operation}', got '{alert_message['operation']}'"
        assert alert_message['taskArn'] == task_arn, \
            f"TaskArn mismatch: expected '{task_arn}', got '{alert_message['taskArn']}'"
        assert alert_message['errorType'] == error_type, \
            f"ErrorType mismatch: expected '{error_type}', got '{alert_message['errorType']}'"
        assert alert_message['errorMessage'] == error_message, \
            f"ErrorMessage mismatch: expected '{error_message}', got '{alert_message['errorMessage']}'"
        assert alert_message['retryAttempts'] == retry_attempts, \
            f"RetryAttempts mismatch: expected {retry_attempts}, got {alert_message['retryAttempts']}"
        assert alert_message['executionArn'] == execution_arn, \
            f"ExecutionArn mismatch: expected '{execution_arn}', got '{alert_message['executionArn']}'"
        
        # Property 3: Severity must always be CRITICAL
        assert alert_message['severity'] == 'CRITICAL', \
            f"Severity must be 'CRITICAL', got '{alert_message['severity']}'"
        
        # Property 4: Timestamp must be present and in ISO 8601 format
        assert 'timestamp' in alert_message, "Timestamp field is missing"
        assert isinstance(alert_message['timestamp'], str), "Timestamp must be a string"
        assert len(alert_message['timestamp']) > 0, "Timestamp must not be empty"
        # Verify ISO 8601 format (basic check for presence of 'T' and 'Z')
        assert 'T' in alert_message['timestamp'], "Timestamp must be in ISO 8601 format with 'T' separator"
        assert alert_message['timestamp'].endswith('Z'), "Timestamp must end with 'Z' (UTC)"
        
        # Property 5: RecommendedAction must be present and non-empty
        assert 'recommendedAction' in alert_message, "RecommendedAction field is missing"
        assert isinstance(alert_message['recommendedAction'], str), "RecommendedAction must be a string"
        assert len(alert_message['recommendedAction']) > 0, "RecommendedAction must not be empty"
        
        # If a custom recommended action was provided, it should be used
        if recommended_action is not None:
            assert alert_message['recommendedAction'] == recommended_action, \
                f"RecommendedAction mismatch: expected '{recommended_action}', got '{alert_message['recommendedAction']}'"
        
        # Property 6: All string fields must be non-empty
        string_fields = ['severity', 'component', 'operation', 'taskArn', 'errorType', 
                        'errorMessage', 'timestamp', 'executionArn', 'recommendedAction']
        for field in string_fields:
            assert isinstance(alert_message[field], str), f"Field '{field}' must be a string"
            assert len(alert_message[field]) > 0, f"Field '{field}' must not be empty"
        
        # Property 7: RetryAttempts must be a non-negative integer
        assert isinstance(alert_message['retryAttempts'], int), "RetryAttempts must be an integer"
        assert alert_message['retryAttempts'] >= 0, "RetryAttempts must be non-negative"
