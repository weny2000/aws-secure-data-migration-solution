# Unit tests for Monitoring Agent

import pytest
import time
import sys
import os
from unittest.mock import Mock, patch, MagicMock
from hypothesis import given, strategies as st, settings
from botocore.exceptions import ClientError

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from monitoring_agent.agent import collect_database_metrics


class TestMonitoringAgent:
    """Test suite for Monitoring Agent"""
    
    def test_cloudwatch_publishing_with_mocked_client(self):
        """Test CloudWatch publishing with mocked boto3 client"""
        from monitoring_agent.agent import publish_metrics_to_cloudwatch
        
        # Prepare test data
        metrics = [
            {'MetricName': 'ActiveConnections', 'Value': 50, 'Unit': 'Count'},
            {'MetricName': 'CPUUtilization', 'Value': 75.5, 'Unit': 'Percent'}
        ]
        database_instance = 'test-db-01'
        environment = 'production'
        
        # Mock the CloudWatch client
        with patch('monitoring_agent.agent.cloudwatch') as mock_cloudwatch:
            # Execute the function
            publish_metrics_to_cloudwatch(metrics, database_instance, environment)
            
            # Verify put_metric_data was called once
            assert mock_cloudwatch.put_metric_data.call_count == 1
            
            # Verify the call arguments
            call_kwargs = mock_cloudwatch.put_metric_data.call_args[1]
            assert call_kwargs['Namespace'] == 'Custom/OnPremDB'
            assert len(call_kwargs['MetricData']) == 2
            
            # Verify dimensions are correctly set
            for metric in call_kwargs['MetricData']:
                assert len(metric['Dimensions']) == 2
                dimension_dict = {d['Name']: d['Value'] for d in metric['Dimensions']}
                assert dimension_dict['DatabaseInstance'] == database_instance
                assert dimension_dict['Environment'] == environment
    
    def test_database_connection_with_mock(self):
        """Test database connection with mocked database client"""
        from monitoring_agent.agent import collect_database_metrics
        
        # Mock database connection (implementation will vary based on actual DB client)
        with patch('monitoring_agent.agent.collect_database_metrics') as mock_collect:
            # Configure mock to return expected metrics
            mock_collect.return_value = [
                {'MetricName': 'ActiveConnections', 'Value': 100, 'Unit': 'Count'},
                {'MetricName': 'CPUUtilization', 'Value': 80.0, 'Unit': 'Percent'}
            ]
            
            # Execute the function
            result = collect_database_metrics()
            
            # Verify the result
            assert result is not None
            assert len(result) == 2
            assert result[0]['MetricName'] == 'ActiveConnections'
            assert result[1]['MetricName'] == 'CPUUtilization'
    
    def test_retry_logic_for_connection_failures(self):
        """Test retry logic for connection failures"""
        from monitoring_agent.agent import collect_and_publish_with_retry
        from botocore.exceptions import ClientError
        
        # Mock the CloudWatch client to simulate failures then success
        with patch('monitoring_agent.agent.cloudwatch') as mock_cloudwatch:
            # First two calls fail with throttling, third succeeds
            mock_cloudwatch.put_metric_data.side_effect = [
                ClientError({'Error': {'Code': 'ThrottlingException'}}, 'PutMetricData'),
                ClientError({'Error': {'Code': 'ThrottlingException'}}, 'PutMetricData'),
                None  # Success on third attempt
            ]
            
            metrics = [{'MetricName': 'ActiveConnections', 'Value': 50, 'Unit': 'Count'}]
            
            # Mock time.sleep to avoid actual delays in tests
            with patch('time.sleep'):
                # Execute with retry logic
                result = collect_and_publish_with_retry(metrics, 'test-db', 'test')
                
                # Verify it retried and eventually succeeded
                assert mock_cloudwatch.put_metric_data.call_count == 3
                assert result is True
    
    def test_exponential_backoff_implementation(self):
        """Test exponential backoff implementation"""
        from monitoring_agent.agent import collect_and_publish_with_retry
        from botocore.exceptions import ClientError
        
        # Track sleep durations to verify exponential backoff
        sleep_durations = []
        
        def mock_sleep(duration):
            sleep_durations.append(duration)
        
        with patch('monitoring_agent.agent.cloudwatch') as mock_cloudwatch:
            # Simulate multiple failures
            mock_cloudwatch.put_metric_data.side_effect = [
                ClientError({'Error': {'Code': 'ThrottlingException'}}, 'PutMetricData'),
                ClientError({'Error': {'Code': 'ThrottlingException'}}, 'PutMetricData'),
                None  # Success
            ]
            
            metrics = [{'MetricName': 'ActiveConnections', 'Value': 50, 'Unit': 'Count'}]
            
            # Mock time.sleep to capture backoff durations
            with patch('time.sleep', side_effect=mock_sleep):
                collect_and_publish_with_retry(metrics, 'test-db', 'test')
                
                # Verify exponential backoff pattern (5s, 10s, 20s, etc.)
                assert len(sleep_durations) >= 2
                # First retry should wait 5 seconds
                assert sleep_durations[0] == 5
                # Second retry should wait 10 seconds (5 * 2^1)
                assert sleep_durations[1] == 10
    
    def test_retry_exhaustion_logs_critical_error(self):
        """Test that exhausting all retries logs a critical error"""
        from monitoring_agent.agent import collect_and_publish_with_retry
        from botocore.exceptions import ClientError
        
        with patch('monitoring_agent.agent.cloudwatch') as mock_cloudwatch:
            with patch('monitoring_agent.agent.logger') as mock_logger:
                # All attempts fail
                mock_cloudwatch.put_metric_data.side_effect = ClientError(
                    {'Error': {'Code': 'ThrottlingException'}}, 'PutMetricData'
                )
                
                metrics = [{'MetricName': 'ActiveConnections', 'Value': 50, 'Unit': 'Count'}]
                
                with patch('time.sleep'):
                    result = collect_and_publish_with_retry(metrics, 'test-db', 'test', max_retries=3)
                    
                    # Verify critical error was logged
                    assert mock_logger.critical.called
                    assert result is False
                    # Should have attempted 3 times
                    assert mock_cloudwatch.put_metric_data.call_count == 3


class TestMonitoringAgentProperties:
    """Property-based tests for Monitoring Agent"""
    
    @given(
        connection_count=st.integers(min_value=0, max_value=1000),
        cpu_utilization=st.floats(min_value=0.0, max_value=100.0, allow_nan=False, allow_infinity=False)
    )
    @settings(max_examples=100)
    def test_metric_collection_completeness(self, connection_count, cpu_utilization):
        """
        Feature: aws-dms-load-aware-migration, Property 3: Monitoring agent metric collection completeness
        
        Property: For any execution of the monitoring agent, it should successfully collect 
        all required database metrics (connection count and CPU load) from the source database 
        without missing any configured metric.
        
        Validates: Requirements 3.1
        """
        # Execute the monitoring agent's metric collection
        # The function should work regardless of the actual database state
        collected_metrics = collect_database_metrics()
        
        # Property: All required metrics must be collected
        # The function should return a list of metric dictionaries
        assert collected_metrics is not None, "collect_database_metrics returned None"
        assert isinstance(collected_metrics, list), "collect_database_metrics should return a list"
        assert len(collected_metrics) >= 2, "Should collect at least 2 metrics (ActiveConnections and CPUUtilization)"
        
        # Extract metric names from collected metrics
        metric_names = {metric['MetricName'] for metric in collected_metrics}
        required_metrics = {'ActiveConnections', 'CPUUtilization'}
        
        # Verify that all required metrics are present
        assert required_metrics.issubset(metric_names), \
            f"Missing required metrics. Expected {required_metrics}, got {metric_names}"
        
        # Verify that each metric has the required fields for CloudWatch
        for metric in collected_metrics:
            assert 'MetricName' in metric, f"Metric {metric} missing 'MetricName' field"
            assert 'Value' in metric, f"Metric {metric} missing 'Value' field"
            assert 'Unit' in metric, f"Metric {metric} missing 'Unit' field"
            
            # Verify metric values are within expected ranges
            if metric['MetricName'] == 'ActiveConnections':
                assert metric['Value'] >= 0, "ActiveConnections cannot be negative"
                assert metric['Unit'] == 'Count', "ActiveConnections should use 'Count' unit"
            elif metric['MetricName'] == 'CPUUtilization':
                assert 0 <= metric['Value'] <= 100, "CPUUtilization should be between 0 and 100"
                assert metric['Unit'] == 'Percent', "CPUUtilization should use 'Percent' unit"
    
    @given(
        metrics=st.lists(
            st.fixed_dictionaries({
                'MetricName': st.sampled_from(['ActiveConnections', 'CPUUtilization']),
                'Value': st.one_of(
                    st.integers(min_value=0, max_value=1000),  # For ActiveConnections
                    st.floats(min_value=0.0, max_value=100.0, allow_nan=False, allow_infinity=False)  # For CPUUtilization
                ),
                'Unit': st.sampled_from(['Count', 'Percent'])
            }),
            min_size=1,
            max_size=10
        ),
        database_instance=st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters='-_')),
        environment=st.sampled_from(['production', 'staging', 'development', 'test'])
    )
    @settings(max_examples=100)
    def test_cloudwatch_publishing_correctness(self, metrics, database_instance, environment):
        """
        Feature: aws-dms-load-aware-migration, Property 4: Monitoring agent CloudWatch publishing correctness
        
        Property: For any set of collected metrics, when the monitoring agent publishes to CloudWatch,
        the metrics should be published under the correct custom namespace with all required dimensions
        (DatabaseInstance, Environment) properly set.
        
        Validates: Requirements 3.2
        """
        from monitoring_agent.agent import publish_metrics_to_cloudwatch
        
        # Mock the CloudWatch client to capture the API call
        with patch('monitoring_agent.agent.cloudwatch') as mock_cloudwatch:
            # Execute the publish function
            publish_metrics_to_cloudwatch(metrics, database_instance, environment)
            
            # Property: CloudWatch put_metric_data should be called
            assert mock_cloudwatch.put_metric_data.called, \
                "CloudWatch put_metric_data was not called"
            
            # Get the call arguments
            call_args = mock_cloudwatch.put_metric_data.call_args
            
            # Property: Namespace must be 'Custom/OnPremDB'
            assert 'Namespace' in call_args[1], "Namespace parameter missing"
            assert call_args[1]['Namespace'] == 'Custom/OnPremDB', \
                f"Expected namespace 'Custom/OnPremDB', got '{call_args[1]['Namespace']}'"
            
            # Property: MetricData must be present
            assert 'MetricData' in call_args[1], "MetricData parameter missing"
            metric_data = call_args[1]['MetricData']
            assert isinstance(metric_data, list), "MetricData should be a list"
            assert len(metric_data) > 0, "MetricData should not be empty"
            
            # Property: Each metric must have required dimensions
            required_dimension_names = {'DatabaseInstance', 'Environment'}
            for metric in metric_data:
                assert 'Dimensions' in metric, f"Metric {metric.get('MetricName')} missing Dimensions"
                
                dimensions = metric['Dimensions']
                assert isinstance(dimensions, list), "Dimensions should be a list"
                
                dimension_names = {dim['Name'] for dim in dimensions}
                assert required_dimension_names.issubset(dimension_names), \
                    f"Missing required dimensions. Expected {required_dimension_names}, got {dimension_names}"
                
                # Verify dimension values are set correctly
                for dim in dimensions:
                    if dim['Name'] == 'DatabaseInstance':
                        assert dim['Value'] == database_instance, \
                            f"DatabaseInstance dimension value mismatch: expected '{database_instance}', got '{dim['Value']}'"
                    elif dim['Name'] == 'Environment':
                        assert dim['Value'] == environment, \
                            f"Environment dimension value mismatch: expected '{environment}', got '{dim['Value']}'"


    @given(
        connection_count=st.integers(min_value=0, max_value=1000),
        cpu_utilization=st.floats(min_value=0.0, max_value=100.0, allow_nan=False, allow_infinity=False),
        database_instance=st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters='-_')),
        environment=st.sampled_from(['production', 'staging', 'development', 'test'])
    )
    @settings(max_examples=100)
    def test_end_to_end_metric_collection_and_publishing(self, connection_count, cpu_utilization, database_instance, environment):
        """
        Feature: aws-dms-load-aware-migration, Property 1: Monitoring agent metric collection and publishing
        
        Property: For any execution of the monitoring agent, it should successfully collect 
        database metrics (connection count, CPU load) and publish them to CloudWatch under 
        the correct custom namespace with proper dimensions.
        
        This is an end-to-end test that verifies the complete flow from metric collection 
        to CloudWatch publishing.
        
        Validates: Requirements 3.1, 3.2
        """
        from monitoring_agent.agent import collect_database_metrics, publish_metrics_to_cloudwatch
        
        # Step 1: Collect metrics
        collected_metrics = collect_database_metrics()
        
        # Verify metrics were collected
        assert collected_metrics is not None, "Metrics collection failed"
        assert isinstance(collected_metrics, list), "Collected metrics should be a list"
        assert len(collected_metrics) >= 2, "Should collect at least 2 metrics"
        
        # Verify required metrics are present
        metric_names = {metric['MetricName'] for metric in collected_metrics}
        required_metrics = {'ActiveConnections', 'CPUUtilization'}
        assert required_metrics.issubset(metric_names), \
            f"Missing required metrics. Expected {required_metrics}, got {metric_names}"
        
        # Step 2: Publish metrics to CloudWatch
        with patch('monitoring_agent.agent.cloudwatch') as mock_cloudwatch:
            # Execute the publish function
            publish_metrics_to_cloudwatch(collected_metrics, database_instance, environment)
            
            # Verify CloudWatch API was called
            assert mock_cloudwatch.put_metric_data.called, \
                "CloudWatch put_metric_data was not called"
            
            # Get the call arguments
            call_args = mock_cloudwatch.put_metric_data.call_args
            
            # Property 1: Namespace must be 'Custom/OnPremDB'
            assert 'Namespace' in call_args[1], "Namespace parameter missing"
            assert call_args[1]['Namespace'] == 'Custom/OnPremDB', \
                f"Expected namespace 'Custom/OnPremDB', got '{call_args[1]['Namespace']}'"
            
            # Property 2: MetricData must contain all collected metrics
            assert 'MetricData' in call_args[1], "MetricData parameter missing"
            published_metrics = call_args[1]['MetricData']
            assert len(published_metrics) == len(collected_metrics), \
                f"Not all metrics were published. Collected {len(collected_metrics)}, published {len(published_metrics)}"
            
            # Property 3: Each published metric must have correct dimensions
            required_dimension_names = {'DatabaseInstance', 'Environment'}
            for metric in published_metrics:
                assert 'Dimensions' in metric, f"Metric {metric.get('MetricName')} missing Dimensions"
                
                dimensions = metric['Dimensions']
                dimension_names = {dim['Name'] for dim in dimensions}
                assert required_dimension_names.issubset(dimension_names), \
                    f"Missing required dimensions in published metric"
                
                # Verify dimension values
                dimension_dict = {dim['Name']: dim['Value'] for dim in dimensions}
                assert dimension_dict['DatabaseInstance'] == database_instance, \
                    f"DatabaseInstance mismatch: expected '{database_instance}', got '{dimension_dict['DatabaseInstance']}'"
                assert dimension_dict['Environment'] == environment, \
                    f"Environment mismatch: expected '{environment}', got '{dimension_dict['Environment']}'"
            
            # Property 4: Metric names and values should be preserved
            published_metric_names = {m['MetricName'] for m in published_metrics}
            collected_metric_names = {m['MetricName'] for m in collected_metrics}
            assert published_metric_names == collected_metric_names, \
                f"Metric names changed during publishing. Collected: {collected_metric_names}, Published: {published_metric_names}"
