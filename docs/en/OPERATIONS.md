# Operations Runbook

This runbook provides operational procedures for managing the AWS DMS Load-Aware Migration system.

## Table of Contents

1. [Daily Operations](#daily-operations)
2. [Monitoring Dashboard Setup](#monitoring-dashboard-setup)
3. [Responding to Alerts](#responding-to-alerts)
4. [Maintenance Procedures](#maintenance-procedures)
5. [Performance Tuning](#performance-tuning)
6. [Emergency Procedures](#emergency-procedures)

---

## Daily Operations

### Morning Health Check (15 minutes)

**1. Verify System Status**

```bash
# Check DMS Task Status
aws dms describe-replication-tasks \
  --filters Name=replication-task-arn,Values=<TASK_ARN> \
  --query 'ReplicationTasks[0].[Status,ReplicationTaskStats]'

# Expected: Status should be 'running' or 'stopped' (not 'failed')
```

**2. Review Replication Metrics**

- Navigate to CloudWatch Dashboard (see [Monitoring Dashboard Setup](#monitoring-dashboard-setup))
- Check key metrics:
  - **Replication Lag**: Should be < 5 minutes during active replication
  - **CDC Latency**: Should be < 60 seconds
  - **Tables in Error State**: Should be 0
  - **Full Load Progress**: Should be 100% (after initial load)

**3. Verify Monitoring Agent**

```bash
# SSH to on-premises monitoring server
ssh monitoring@<on-prem-server>

# Check monitoring agent status
systemctl status dms-monitoring-agent

# Verify recent metric publications (check logs)
tail -n 50 /var/log/dms-monitoring-agent/agent.log | grep "Metrics published successfully"
```

**4. Review CloudWatch Alarms**

- Check for any alarms in ALARM state
- Review alarm history for patterns (frequent flapping indicates threshold tuning needed)

**5. Check VPN Tunnel Health**

```bash
# Check VPN connection status
aws ec2 describe-vpn-connections \
  --vpn-connection-ids <VPN_CONNECTION_ID> \
  --query 'VpnConnections[0].VgwTelemetry'

# Expected: Both tunnels should show Status='UP'
```

**6. Review Step Functions Executions**

```bash
# List recent executions
aws stepfunctions list-executions \
  --state-machine-arn <STATE_MACHINE_ARN> \
  --max-results 10

# Check for any FAILED executions
```

### Weekly Tasks

**1. Review Replication Performance Trends**
- Analyze replication lag trends over the past week
- Identify peak load periods and verify DMS task paused appropriately
- Review Lambda invocation patterns and error rates

**2. Verify Data Consistency**
- Run row count validation queries on source and target databases
- Compare critical table checksums between source and target
- Document any discrepancies for investigation

**3. Review Costs**
- Check AWS Cost Explorer for DMS, Lambda, and data transfer costs
- Verify costs are within expected budget
- Identify optimization opportunities

**4. Update Documentation**
- Document any configuration changes made during the week
- Update runbook with lessons learned from incidents
- Review and update alarm thresholds based on observed patterns

### Monthly Tasks

**1. Security Review**
- Review IAM policies for least-privilege compliance
- Audit CloudWatch Logs for suspicious activity
- Verify VPN encryption certificates are not expiring soon

**2. Capacity Planning**
- Review DMS instance utilization (CPU, memory, storage)
- Assess if instance sizing is appropriate
- Plan for scaling if migration workload increases

**3. Backup Verification**
- Verify IaC configurations are committed to version control
- Test restoration of Lambda function from backup
- Validate disaster recovery procedures documentation is current

---

## Monitoring Dashboard Setup

### CloudWatch Dashboard Creation

**1. Create Custom Dashboard**

Navigate to CloudWatch Console → Dashboards → Create Dashboard

**2. Add DMS Replication Metrics**

Add the following widgets:


**Widget 1: DMS Task Status**
- Metric: `AWS/DMS` → `CDCLatencySource`
- Statistic: Average
- Period: 1 minute
- Dimensions: ReplicationTaskIdentifier=<your-task-id>

**Widget 2: Replication Lag**
- Metric: `AWS/DMS` → `CDCLatencyTarget`
- Statistic: Average
- Period: 1 minute
- Dimensions: ReplicationTaskIdentifier=<your-task-id>

**Widget 3: Full Load Progress**
- Metric: `AWS/DMS` → `FullLoadThroughputRowsSource`
- Statistic: Sum
- Period: 5 minutes
- Dimensions: ReplicationTaskIdentifier=<your-task-id>

**Widget 4: Tables in Error State**
- Metric: `AWS/DMS` → `FullLoadThroughputRowsTarget`
- Statistic: Sum
- Period: 5 minutes
- Dimensions: ReplicationTaskIdentifier=<your-task-id>

**3. Add Custom Monitoring Agent Metrics**

**Widget 5: Source Database Active Connections**
- Metric: `Custom/OnPremDB` → `ActiveConnections`
- Statistic: Average
- Period: 1 minute
- Dimensions: DatabaseInstance=<your-db-instance>, Environment=production
- Add horizontal annotations for high/low thresholds

**Widget 6: Source Database CPU Utilization**
- Metric: `Custom/OnPremDB` → `CPUUtilization`
- Statistic: Average
- Period: 1 minute
- Dimensions: DatabaseInstance=<your-db-instance>, Environment=production

**4. Add Lambda Metrics**

**Widget 7: DMS Controller Invocations**
- Metric: `AWS/Lambda` → `Invocations`
- Statistic: Sum
- Period: 5 minutes
- Dimensions: FunctionName=DMSController

**Widget 8: DMS Controller Errors**
- Metric: `AWS/Lambda` → `Errors`
- Statistic: Sum
- Period: 5 minutes
- Dimensions: FunctionName=DMSController

**Widget 9: Lambda Duration**
- Metric: `AWS/Lambda` → `Duration`
- Statistic: Average
- Period: 5 minutes
- Dimensions: FunctionName=DMSController

**5. Add Step Functions Metrics**

**Widget 10: State Machine Executions**
- Metric: `AWS/States` → `ExecutionsStarted`
- Statistic: Sum
- Period: 5 minutes
- Dimensions: StateMachineArn=<your-state-machine-arn>


**Widget 11: State Machine Failures**
- Metric: `AWS/States` → `ExecutionsFailed`
- Statistic: Sum
- Period: 5 minutes
- Dimensions: StateMachineArn=<your-state-machine-arn>

**6. Add VPN Metrics**

**Widget 12: VPN Tunnel Status**
- Metric: `AWS/VPN` → `TunnelState`
- Statistic: Maximum
- Period: 1 minute
- Dimensions: VpnId=<your-vpn-id>

**Widget 13: VPN Data In/Out**
- Metrics: `AWS/VPN` → `TunnelDataIn`, `TunnelDataOut`
- Statistic: Sum
- Period: 5 minutes
- Dimensions: VpnId=<your-vpn-id>

**7. Save Dashboard**

Save the dashboard with name: `DMS-LoadAware-Migration-Dashboard`

### Setting Up Dashboard Alerts

Configure CloudWatch Alarms for critical metrics:

```bash
# High Load Alarm (already configured during deployment)
aws cloudwatch put-metric-alarm \
  --alarm-name OnPremDB-HighLoad \
  --alarm-description "Triggers when source DB load exceeds threshold" \
  --metric-name ActiveConnections \
  --namespace Custom/OnPremDB \
  --statistic Average \
  --period 60 \
  --evaluation-periods 2 \
  --threshold 140 \
  --comparison-operator GreaterThanThreshold \
  --alarm-actions <CONTROL_SNS_TOPIC_ARN>

# Low Load Alarm
aws cloudwatch put-metric-alarm \
  --alarm-name OnPremDB-LowLoad \
  --alarm-description "Triggers when source DB load falls below threshold" \
  --metric-name ActiveConnections \
  --namespace Custom/OnPremDB \
  --statistic Average \
  --period 60 \
  --evaluation-periods 3 \
  --threshold 60 \
  --comparison-operator LessThanThreshold \
  --alarm-actions <CONTROL_SNS_TOPIC_ARN>

# VPN Tunnel Down Alarm
aws cloudwatch put-metric-alarm \
  --alarm-name VPN-Tunnel-Down \
  --alarm-description "Triggers when VPN tunnel goes down" \
  --metric-name TunnelState \
  --namespace AWS/VPN \
  --statistic Maximum \
  --period 60 \
  --evaluation-periods 2 \
  --threshold 0 \
  --comparison-operator LessThanOrEqualToThreshold \
  --alarm-actions <ADMIN_ALERT_SNS_TOPIC_ARN>
```

---

## Responding to Alerts

### High Load Alarm Triggered

**What it means**: Source database load exceeded threshold; DMS task should pause

**Expected System Behavior**:
1. HighLoadAlarm triggers
2. SNS message sent to Control SNS Topic
3. Step Functions state machine starts
4. DMS Controller Lambda invoked with action='stop'
5. DMS task transitions to 'stopped' state


**Verification Steps**:
1. Check DMS task status: Should transition to 'stopped' within 2-3 minutes
2. Review Step Functions execution: Should show successful completion
3. Monitor source database load: Should stabilize or decrease

**If DMS Task Does Not Stop**:
1. Check Step Functions execution for errors
2. Review Lambda logs in CloudWatch Logs
3. Verify DMS task is not in a transitional state ('stopping', 'starting')
4. If task is stuck, manually stop via AWS Console or CLI:
   ```bash
   aws dms stop-replication-task --replication-task-arn <TASK_ARN>
   ```

### Low Load Alarm Triggered

**What it means**: Source database load fell below threshold; DMS task should resume

**Expected System Behavior**:
1. LowLoadAlarm triggers
2. SNS message sent to Control SNS Topic
3. Step Functions state machine starts
4. DMS Controller Lambda invoked with action='start'
5. DMS task transitions to 'running' state

**Verification Steps**:
1. Check DMS task status: Should transition to 'running' within 2-3 minutes
2. Verify replication resumes: Check CDC latency metrics
3. Monitor replication lag: Should start decreasing

**If DMS Task Does Not Start**:
1. Check Step Functions execution for errors
2. Review Lambda logs for error details
3. Verify DMS task is in 'stopped' or 'ready' state
4. If task is in 'failed' state, investigate DMS task logs
5. Manual start if needed:
   ```bash
   aws dms start-replication-task \
     --replication-task-arn <TASK_ARN> \
     --start-replication-task-type resume-processing
   ```

### Admin Alert: DMS Control Operation Failed

**What it means**: Step Functions exhausted all retry attempts; manual intervention required

**Immediate Actions**:
1. Check the alert message for error details (errorType, errorMessage)
2. Review Step Functions execution history in AWS Console
3. Check DMS task current state:
   ```bash
   aws dms describe-replication-tasks \
     --filters Name=replication-task-arn,Values=<TASK_ARN>
   ```

**Common Failure Scenarios**:

**Scenario 1: InvalidResourceStateException**
- **Cause**: Task is in transitional state ('stopping', 'starting')
- **Resolution**: Wait 5-10 minutes for task to reach stable state, then retry operation manually
- **Prevention**: Increase retry backoff intervals in Step Functions

**Scenario 2: ResourceNotFoundException**
- **Cause**: DMS task was deleted or ARN is incorrect
- **Resolution**: Verify task exists, update Lambda environment variable if ARN changed
- **Prevention**: Implement CloudWatch alarm for DMS task deletion events

**Scenario 3: AccessDeniedException**
- **Cause**: Lambda IAM role lacks required permissions
- **Resolution**: Review and update Lambda execution role IAM policy
- **Prevention**: Regular IAM policy audits


### VPN Tunnel Down Alert

**What it means**: VPN connection to on-premises data center is down

**Immediate Actions**:
1. Verify VPN tunnel status:
   ```bash
   aws ec2 describe-vpn-connections --vpn-connection-ids <VPN_CONNECTION_ID>
   ```
2. Check on-premises VPN device status
3. Review VPN tunnel logs for error messages

**Impact**:
- DMS replication will fail (cannot reach source database)
- Monitoring agent cannot publish metrics to CloudWatch

**Resolution Steps**:
1. Check on-premises firewall rules
2. Verify VPN device configuration (pre-shared keys, IP addresses)
3. Test network connectivity from on-premises to AWS
4. If one tunnel is down but other is up, traffic should failover automatically
5. If both tunnels are down, contact network team and AWS Support

**Recovery Verification**:
1. Verify both VPN tunnels show Status='UP'
2. Test connectivity from DMS instance to source database
3. Restart DMS task if it failed during VPN outage
4. Verify monitoring agent resumes metric publication

### Monitoring Agent Failure

**What it means**: Monitoring agent stopped publishing metrics

**Detection**:
- No recent data points in `Custom/OnPremDB` metrics
- CloudWatch alarm: `MonitoringAgent-NoData`

**Troubleshooting Steps**:
1. SSH to monitoring server and check agent status:
   ```bash
   systemctl status dms-monitoring-agent
   ```
2. Review agent logs:
   ```bash
   tail -n 100 /var/log/dms-monitoring-agent/agent.log
   ```
3. Common issues:
   - Database connection failure: Check database credentials
   - CloudWatch API throttling: Check for ThrottlingException in logs
   - Network connectivity: Verify VPN tunnel is up

**Resolution**:
1. Restart monitoring agent:
   ```bash
   systemctl restart dms-monitoring-agent
   ```
2. Verify metrics resume publishing within 2-3 minutes
3. If issue persists, check database connectivity and AWS credentials

### Replication Lag Exceeds Threshold

**What it means**: Target database is falling behind source database

**Acceptable Lag**:
- During active replication: < 5 minutes
- During high-load pause: Lag will increase (expected)

**Troubleshooting**:
1. Check if DMS task is running:
   ```bash
   aws dms describe-replication-tasks --filters Name=replication-task-arn,Values=<TASK_ARN>
   ```
2. Review DMS task statistics for bottlenecks
3. Check target database performance (CPU, IOPS, connections)
4. Review DMS instance utilization

**Resolution**:
- If target database is bottleneck: Scale up RDS instance
- If DMS instance is bottleneck: Increase DMS instance size
- If network is bottleneck: Check VPN bandwidth utilization
- Adjust DMS task settings (batch size, commit rate)

---

## Maintenance Procedures


### DMS Instance Updates

**When to Update**:
- AWS releases critical security patches
- Performance issues require instance size change
- Storage capacity needs increase

**Pre-Update Checklist**:
1. Schedule maintenance window during low-load period
2. Notify stakeholders of planned downtime
3. Take snapshot of current DMS task configuration
4. Document current replication lag baseline
5. Verify rollback procedure

**Update Procedure**:

**Option 1: Modify Existing Instance (Requires Downtime)**

```bash
# 1. Stop DMS task
aws dms stop-replication-task --replication-task-arn <TASK_ARN>

# 2. Wait for task to stop
aws dms describe-replication-tasks \
  --filters Name=replication-task-arn,Values=<TASK_ARN> \
  --query 'ReplicationTasks[0].Status'

# 3. Modify replication instance
aws dms modify-replication-instance \
  --replication-instance-arn <INSTANCE_ARN> \
  --replication-instance-class dms.r5.large \
  --apply-immediately

# 4. Wait for modification to complete (10-15 minutes)
aws dms describe-replication-instances \
  --filters Name=replication-instance-arn,Values=<INSTANCE_ARN> \
  --query 'ReplicationInstances[0].ReplicationInstanceStatus'

# 5. Restart DMS task
aws dms start-replication-task \
  --replication-task-arn <TASK_ARN> \
  --start-replication-task-type resume-processing
```

**Option 2: Blue-Green Deployment (Minimal Downtime)**

1. Create new DMS instance with updated configuration
2. Create new endpoints pointing to same databases
3. Create new task with same configuration
4. Start new task and verify replication
5. Update Lambda environment variable to point to new task ARN
6. Monitor for 24 hours
7. Delete old DMS instance and task

**Post-Update Verification**:
1. Verify DMS task status is 'running'
2. Check replication lag returns to baseline
3. Monitor for errors in CloudWatch Logs
4. Verify monitoring and alerting still functional
5. Run data validation queries

### Lambda Function Updates

**When to Update**:
- Bug fixes in DMS Controller logic
- New features or enhancements
- Security patches for dependencies

**Update Procedure**:

```bash
# 1. Update Lambda code locally
cd src/lambda/dms_controller

# 2. Run tests
pytest tests/

# 3. Package Lambda function
./package.sh  # or package.ps1 on Windows

# 4. Update Lambda function
aws lambda update-function-code \
  --function-name DMSController \
  --zip-file fileb://dist/lambda.zip

# 5. Publish new version
aws lambda publish-version --function-name DMSController

# 6. Update alias to point to new version (blue-green)
aws lambda update-alias \
  --function-name DMSController \
  --name production \
  --function-version <NEW_VERSION>
```

**Rollback Procedure**:
```bash
# Point alias back to previous version
aws lambda update-alias \
  --function-name DMSController \
  --name production \
  --function-version <PREVIOUS_VERSION>
```

### Step Functions State Machine Updates

**When to Update**:
- Modify retry logic parameters
- Add new error handling states
- Change notification behavior


**Update Procedure**:

```bash
# 1. Update state machine definition in infrastructure/step_functions/state_machine.json

# 2. Validate JSON syntax
cat infrastructure/step_functions/state_machine.json | jq .

# 3. Update state machine
aws stepfunctions update-state-machine \
  --state-machine-arn <STATE_MACHINE_ARN> \
  --definition file://infrastructure/step_functions/state_machine.json

# 4. Test with a manual execution
aws stepfunctions start-execution \
  --state-machine-arn <STATE_MACHINE_ARN> \
  --input '{"action":"start"}'
```

**Note**: Updating state machine definition does not affect currently running executions.

### Monitoring Agent Updates

**When to Update**:
- Add new metrics to collect
- Fix bugs in metric collection logic
- Update database connection logic

**Update Procedure**:

```bash
# 1. SSH to monitoring server
ssh monitoring@<on-prem-server>

# 2. Stop monitoring agent
sudo systemctl stop dms-monitoring-agent

# 3. Backup current version
sudo cp /opt/dms-monitoring-agent/agent.py /opt/dms-monitoring-agent/agent.py.backup

# 4. Deploy new version
sudo cp agent.py /opt/dms-monitoring-agent/agent.py

# 5. Restart monitoring agent
sudo systemctl start dms-monitoring-agent

# 6. Verify agent is running
sudo systemctl status dms-monitoring-agent

# 7. Check logs for successful metric publication
tail -f /var/log/dms-monitoring-agent/agent.log
```

**Rollback Procedure**:
```bash
sudo systemctl stop dms-monitoring-agent
sudo cp /opt/dms-monitoring-agent/agent.py.backup /opt/dms-monitoring-agent/agent.py
sudo systemctl start dms-monitoring-agent
```

### CloudWatch Alarm Threshold Tuning

**When to Tune**:
- Frequent false positives (alarm flapping)
- Alarms not triggering when they should
- Business requirements change

**Tuning Process**:

1. **Analyze Historical Data**:
   - Review 2-4 weeks of metric data
   - Identify normal operating ranges
   - Identify peak load patterns

2. **Calculate New Thresholds**:
   - High Load Threshold: 70-80% of maximum observed connections
   - Low Load Threshold: 20-30% of maximum observed connections
   - Ensure sufficient gap between thresholds to prevent flapping

3. **Update Alarms**:
   ```bash
   # Update high load threshold
   aws cloudwatch put-metric-alarm \
     --alarm-name OnPremDB-HighLoad \
     --threshold <NEW_THRESHOLD> \
     --evaluation-periods 2
   
   # Update low load threshold
   aws cloudwatch put-metric-alarm \
     --alarm-name OnPremDB-LowLoad \
     --threshold <NEW_THRESHOLD> \
     --evaluation-periods 3
   ```

4. **Monitor for 1 Week**:
   - Track alarm trigger frequency
   - Verify DMS task pause/resume behavior is appropriate
   - Adjust if needed

### Database Credential Rotation

**Frequency**: Every 90 days (recommended)

**Procedure**:


```bash
# 1. Create new credentials in source and target databases

# 2. Update AWS Secrets Manager
aws secretsmanager update-secret \
  --secret-id dms-source-db-credentials \
  --secret-string '{"username":"dms_user","password":"<NEW_PASSWORD>"}'

aws secretsmanager update-secret \
  --secret-id dms-target-db-credentials \
  --secret-string '{"username":"dms_user","password":"<NEW_PASSWORD>"}'

# 3. Update DMS endpoints
aws dms modify-endpoint \
  --endpoint-arn <SOURCE_ENDPOINT_ARN> \
  --username dms_user \
  --password <NEW_PASSWORD>

aws dms modify-endpoint \
  --endpoint-arn <TARGET_ENDPOINT_ARN> \
  --username dms_user \
  --password <NEW_PASSWORD>

# 4. Test endpoints
aws dms test-connection \
  --replication-instance-arn <INSTANCE_ARN> \
  --endpoint-arn <SOURCE_ENDPOINT_ARN>

aws dms test-connection \
  --replication-instance-arn <INSTANCE_ARN> \
  --endpoint-arn <TARGET_ENDPOINT_ARN>

# 5. Update monitoring agent configuration
# Edit /opt/dms-monitoring-agent/config.ini with new credentials
# Restart monitoring agent
sudo systemctl restart dms-monitoring-agent
```

---

## Performance Tuning

### DMS Task Performance Optimization

**Symptoms of Poor Performance**:
- Replication lag consistently > 5 minutes
- Full load taking longer than expected
- High DMS instance CPU/memory utilization

**Tuning Parameters**:

**1. Batch Apply Settings**

Edit DMS task settings:
```json
{
  "ChangeProcessingTuning": {
    "BatchApplyEnabled": true,
    "BatchApplyTimeoutMin": 1,
    "BatchApplyTimeoutMax": 30,
    "BatchApplyMemoryLimit": 500,
    "BatchSplitSize": 0,
    "MinTransactionSize": 1000,
    "CommitTimeout": 1
  }
}
```

- Increase `BatchApplyMemoryLimit` if DMS instance has available memory
- Increase `MinTransactionSize` for better throughput (but higher latency)
- Adjust `CommitTimeout` based on target database performance

**2. Full Load Settings**

```json
{
  "FullLoadSettings": {
    "TargetTablePrepMode": "TRUNCATE_BEFORE_LOAD",
    "MaxFullLoadSubTasks": 8,
    "TransactionConsistencyTimeout": 600,
    "CommitRate": 10000
  }
}
```

- Increase `MaxFullLoadSubTasks` for parallel loading (up to 16)
- Increase `CommitRate` for faster bulk loading
- Use `TRUNCATE_BEFORE_LOAD` instead of `DROP_AND_CREATE` for faster prep

**3. LOB Handling**

```json
{
  "TargetMetadata": {
    "SupportLobs": true,
    "FullLobMode": false,
    "LobChunkSize": 64,
    "LimitedSizeLobMode": true,
    "LobMaxSize": 32
  }
}
```

- Use `LimitedSizeLobMode` if LOBs are typically small
- Adjust `LobMaxSize` based on actual LOB sizes in your data
- Increase `LobChunkSize` for better performance with large LOBs

**4. Parallel Apply**

```json
{
  "ChangeProcessingTuning": {
    "ParallelApplyThreads": 4,
    "ParallelApplyBufferSize": 100
  }
}
```

- Increase `ParallelApplyThreads` if target database can handle concurrent writes
- Monitor target database for lock contention


### DMS Instance Sizing

**Current Instance Performance Indicators**:

```bash
# Check DMS instance metrics
aws cloudwatch get-metric-statistics \
  --namespace AWS/DMS \
  --metric-name CPUUtilization \
  --dimensions Name=ReplicationInstanceIdentifier,Value=<INSTANCE_ID> \
  --start-time 2025-11-29T00:00:00Z \
  --end-time 2025-11-30T00:00:00Z \
  --period 3600 \
  --statistics Average,Maximum
```

**Sizing Guidelines**:

| Workload | Instance Class | vCPU | Memory | Use Case |
|----------|---------------|------|--------|----------|
| Small | dms.t3.medium | 2 | 4 GB | < 10 tables, low change rate |
| Medium | dms.r5.large | 2 | 16 GB | 10-50 tables, moderate change rate |
| Large | dms.r5.xlarge | 4 | 32 GB | 50-100 tables, high change rate |
| X-Large | dms.r5.2xlarge | 8 | 64 GB | > 100 tables, very high change rate |

**When to Scale Up**:
- CPU utilization consistently > 80%
- Memory utilization > 85%
- Replication lag increasing despite tuning
- Frequent task failures due to resource constraints

**When to Scale Down**:
- CPU utilization consistently < 30%
- Memory utilization < 40%
- Cost optimization needed after initial full load

### Target Database Performance

**RDS/Aurora Optimization**:

1. **Enable Performance Insights**:
   - Identify slow queries and bottlenecks
   - Monitor wait events

2. **Adjust Connection Pool**:
   - Ensure sufficient connections for DMS task
   - Monitor `DatabaseConnections` metric

3. **Optimize Write Performance**:
   - Increase IOPS for io1/io2 volumes
   - Consider using Aurora for better write scalability
   - Disable unnecessary indexes during full load

4. **Parameter Tuning**:
   ```sql
   -- PostgreSQL
   SET synchronous_commit = OFF;  -- For better write performance (use with caution)
   SET wal_buffers = '16MB';
   
   -- MySQL
   SET innodb_flush_log_at_trx_commit = 2;  -- For better write performance
   SET innodb_buffer_pool_size = <75% of instance memory>;
   ```

### Network Performance

**VPN Bandwidth Optimization**:

1. **Monitor VPN Throughput**:
   ```bash
   aws cloudwatch get-metric-statistics \
     --namespace AWS/VPN \
     --metric-name TunnelDataOut \
     --dimensions Name=VpnId,Value=<VPN_ID> \
     --start-time 2025-11-29T00:00:00Z \
     --end-time 2025-11-30T00:00:00Z \
     --period 3600 \
     --statistics Sum
   ```

2. **Upgrade VPN if Needed**:
   - Standard VPN: Up to 1.25 Gbps per tunnel
   - AWS Transit Gateway: Up to 50 Gbps aggregate
   - Consider AWS Direct Connect for consistent high bandwidth

3. **Compression**:
   - Enable compression in DMS task settings if network is bottleneck
   - Trade CPU for bandwidth

### Monitoring Agent Performance

**Optimize Metric Collection**:

1. **Adjust Collection Frequency**:
   - Default: 60 seconds
   - High-frequency monitoring: 30 seconds (more CloudWatch costs)
   - Low-frequency monitoring: 120 seconds (less responsive)

2. **Optimize Database Queries**:
   ```sql
   -- PostgreSQL: Fast connection count
   SELECT count(*) FROM pg_stat_activity WHERE state = 'active';
   
   -- MySQL: Fast connection count
   SELECT count(*) FROM information_schema.processlist WHERE command != 'Sleep';
   ```

3. **Batch CloudWatch API Calls**:
   - Publish multiple metrics in single PutMetricData call
   - Reduces API call costs and latency

---

## Emergency Procedures


### Complete System Failure

**Scenario**: Multiple components failing simultaneously

**Immediate Actions**:

1. **Assess Impact**:
   - Is source database accessible?
   - Is target database accessible?
   - Is VPN connection up?
   - Are AWS services operational? (Check AWS Service Health Dashboard)

2. **Stabilize Source Database**:
   - If DMS is causing source database issues, manually stop DMS task:
     ```bash
     aws dms stop-replication-task --replication-task-arn <TASK_ARN>
     ```
   - Verify source database returns to normal operation
   - Notify application teams that replication is paused

3. **Triage Components**:
   - Check CloudWatch Logs for all components
   - Review Step Functions execution history
   - Check DMS task logs in CloudWatch

4. **Escalation**:
   - If AWS service issue: Open AWS Support case (Priority: Urgent)
   - If infrastructure issue: Engage infrastructure team
   - If application issue: Engage development team

### DMS Task in Failed State

**Scenario**: DMS task shows Status='failed'

**Diagnosis**:

```bash
# Get detailed task status
aws dms describe-replication-tasks \
  --filters Name=replication-task-arn,Values=<TASK_ARN> \
  --query 'ReplicationTasks[0].[Status,StopReason,ReplicationTaskStats]'

# Check task logs
aws logs tail /aws/dms/<TASK_ID> --follow
```

**Common Failure Causes**:

**1. Source/Target Endpoint Connection Failure**
- **Symptoms**: "Failed to connect to endpoint" in logs
- **Resolution**:
  ```bash
  # Test endpoint connectivity
  aws dms test-connection \
    --replication-instance-arn <INSTANCE_ARN> \
    --endpoint-arn <ENDPOINT_ARN>
  
  # If VPN issue, verify tunnel status
  # If credentials issue, verify database credentials
  # If network issue, check security groups and NACLs
  ```

**2. Table Error**
- **Symptoms**: Specific table(s) in error state
- **Resolution**:
  ```bash
  # Reload specific table
  aws dms reload-tables \
    --replication-task-arn <TASK_ARN> \
    --tables-to-reload '[{"SchemaName":"public","TableName":"users"}]'
  ```

**3. Insufficient Storage**
- **Symptoms**: "Insufficient storage" in logs
- **Resolution**:
  ```bash
  # Increase DMS instance storage
  aws dms modify-replication-instance \
    --replication-instance-arn <INSTANCE_ARN> \
    --allocated-storage 200 \
    --apply-immediately
  ```

**4. Transaction Log Full**
- **Symptoms**: "Transaction log full" or "Cannot read from log"
- **Resolution**:
  - Check source database transaction log space
  - Increase transaction log size on source database
  - Ensure transaction log backups are running

**Recovery Procedure**:

```bash
# 1. Fix underlying issue (see above)

# 2. Resume task
aws dms start-replication-task \
  --replication-task-arn <TASK_ARN> \
  --start-replication-task-type resume-processing

# 3. If resume fails, reload from start
aws dms start-replication-task \
  --replication-task-arn <TASK_ARN> \
  --start-replication-task-type reload-target

# 4. Monitor task status
watch -n 10 'aws dms describe-replication-tasks \
  --filters Name=replication-task-arn,Values=<TASK_ARN> \
  --query "ReplicationTasks[0].Status"'
```

### Data Inconsistency Detected

**Scenario**: Row counts or checksums don't match between source and target

**Immediate Actions**:

1. **Stop Further Replication**:
   ```bash
   aws dms stop-replication-task --replication-task-arn <TASK_ARN>
   ```

2. **Document Inconsistency**:
   - Record affected tables
   - Document row count differences
   - Capture sample data discrepancies

3. **Identify Root Cause**:
   - Check DMS task logs for errors during replication
   - Review table mappings and transformation rules
   - Check for data type incompatibilities


4. **Remediation Options**:

   **Option A: Reload Affected Tables**
   ```bash
   aws dms reload-tables \
     --replication-task-arn <TASK_ARN> \
     --tables-to-reload '[
       {"SchemaName":"public","TableName":"table1"},
       {"SchemaName":"public","TableName":"table2"}
     ]'
   ```

   **Option B: Full Reload**
   ```bash
   # Delete and recreate task with fresh full load
   aws dms delete-replication-task --replication-task-arn <TASK_ARN>
   # Recreate task using Terraform or CloudFormation
   terraform apply
   ```

   **Option C: Manual Data Sync**
   - Export missing/incorrect rows from source
   - Import into target database
   - Resume CDC replication

5. **Verification**:
   - Run validation queries on all affected tables
   - Monitor replication for 24 hours
   - Document incident and root cause

### VPN Complete Outage

**Scenario**: Both VPN tunnels are down

**Immediate Impact**:
- DMS replication cannot reach source database
- Monitoring agent cannot publish metrics
- All replication stops

**Emergency Actions**:

1. **Notify Stakeholders**:
   - Alert application teams that replication is down
   - Provide estimated time to recovery

2. **Engage Network Team**:
   - Troubleshoot VPN connectivity
   - Check on-premises VPN device
   - Verify AWS VPN configuration

3. **Temporary Workaround** (if urgent):
   - Consider temporary Direct Connect if available
   - Consider temporary public endpoint with SSL (security risk - use with caution)

4. **Monitor Source Database**:
   - Ensure transaction logs don't fill up during outage
   - May need to increase log retention

**Recovery Steps**:

```bash
# 1. Verify VPN tunnels are up
aws ec2 describe-vpn-connections \
  --vpn-connection-ids <VPN_CONNECTION_ID> \
  --query 'VpnConnections[0].VgwTelemetry'

# 2. Test connectivity from DMS instance
# (Use Session Manager to access DMS instance if needed)

# 3. Test DMS endpoints
aws dms test-connection \
  --replication-instance-arn <INSTANCE_ARN> \
  --endpoint-arn <SOURCE_ENDPOINT_ARN>

# 4. Resume DMS task
aws dms start-replication-task \
  --replication-task-arn <TASK_ARN> \
  --start-replication-task-type resume-processing

# 5. Restart monitoring agent
ssh monitoring@<on-prem-server>
sudo systemctl restart dms-monitoring-agent
```

### Lambda Function Repeatedly Failing

**Scenario**: DMS Controller Lambda failing on every invocation

**Diagnosis**:

```bash
# Check recent Lambda errors
aws logs tail /aws/lambda/DMSController --follow --filter-pattern "ERROR"

# Check Lambda metrics
aws cloudwatch get-metric-statistics \
  --namespace AWS/Lambda \
  --metric-name Errors \
  --dimensions Name=FunctionName,Value=DMSController \
  --start-time 2025-11-29T00:00:00Z \
  --end-time 2025-11-30T00:00:00Z \
  --period 300 \
  --statistics Sum
```

**Common Issues**:

**1. IAM Permission Denied**
- **Fix**: Update Lambda execution role with required DMS permissions
- **Temporary Workaround**: Manually control DMS task via CLI

**2. Timeout**
- **Fix**: Increase Lambda timeout (default 3 seconds, increase to 30 seconds)
  ```bash
  aws lambda update-function-configuration \
    --function-name DMSController \
    --timeout 30
  ```

**3. Invalid Environment Variable**
- **Fix**: Verify DMS_TASK_ARN environment variable is correct
  ```bash
  aws lambda update-function-configuration \
    --function-name DMSController \
    --environment Variables={DMS_TASK_ARN=<CORRECT_ARN>}
  ```

**Emergency Bypass**:

If Lambda cannot be fixed quickly, manually control DMS task:

```bash
# Disable CloudWatch alarms temporarily
aws cloudwatch disable-alarm-actions --alarm-names OnPremDB-HighLoad OnPremDB-LowLoad

# Manually control DMS task based on load
# During high load:
aws dms stop-replication-task --replication-task-arn <TASK_ARN>

# During low load:
aws dms start-replication-task \
  --replication-task-arn <TASK_ARN> \
  --start-replication-task-type resume-processing

# Re-enable alarms after Lambda is fixed
aws cloudwatch enable-alarm-actions --alarm-names OnPremDB-HighLoad OnPremDB-LowLoad
```


### Source Database Under Extreme Load

**Scenario**: Source database is critically overloaded despite DMS task being stopped

**Immediate Actions**:

1. **Verify DMS Task is Stopped**:
   ```bash
   aws dms describe-replication-tasks \
     --filters Name=replication-task-arn,Values=<TASK_ARN> \
     --query 'ReplicationTasks[0].Status'
   ```

2. **Check for Other Load Sources**:
   - Review active connections on source database
   - Identify long-running queries
   - Check for application issues

3. **Emergency Load Reduction**:
   - Work with application teams to reduce load
   - Consider read replica offloading if available
   - Temporarily disable non-critical batch jobs

4. **Adjust Alarm Thresholds**:
   - If current thresholds are too aggressive, temporarily increase high-load threshold
   - This will allow DMS to pause earlier

### Target Database Failure

**Scenario**: RDS/Aurora target database is unavailable

**Immediate Impact**:
- DMS task will fail
- Replication stops
- Data accumulates in source transaction logs

**Emergency Actions**:

1. **Check RDS Status**:
   ```bash
   aws rds describe-db-instances \
     --db-instance-identifier <TARGET_DB_ID> \
     --query 'DBInstances[0].[DBInstanceStatus,PendingModifiedValues]'
   ```

2. **If RDS is in Maintenance**:
   - Wait for maintenance to complete
   - DMS will automatically retry

3. **If RDS is Failed**:
   - Check RDS events for failure reason
   - Restore from snapshot if necessary
   - Open AWS Support case

4. **Protect Source Database**:
   - Monitor transaction log space
   - May need to temporarily disable transaction log retention
   - Coordinate with DBA team

**Recovery**:

```bash
# 1. Verify target database is accessible
aws rds describe-db-instances \
  --db-instance-identifier <TARGET_DB_ID> \
  --query 'DBInstances[0].Endpoint'

# 2. Test DMS endpoint
aws dms test-connection \
  --replication-instance-arn <INSTANCE_ARN> \
  --endpoint-arn <TARGET_ENDPOINT_ARN>

# 3. Resume replication
aws dms start-replication-task \
  --replication-task-arn <TASK_ARN> \
  --start-replication-task-type resume-processing

# 4. Monitor replication lag closely
# Expect higher lag initially as backlog is processed
```

### Disaster Recovery - Complete Region Failure

**Scenario**: AWS region hosting DMS infrastructure is unavailable

**Preparation** (should be done in advance):
- Maintain IaC configurations in version control
- Document manual failover procedures
- Maintain list of all configuration parameters
- Regular backups of source database

**Recovery Steps**:

1. **Assess Situation**:
   - Check AWS Service Health Dashboard
   - Determine if outage is temporary or extended

2. **If Extended Outage**:
   - Deploy infrastructure in alternate region using Terraform
   - Update VPN configuration to point to new region
   - Recreate DMS task with fresh full load
   - Update monitoring agent CloudWatch region configuration

3. **Communication**:
   - Notify stakeholders of recovery timeline
   - Provide regular status updates
   - Document lessons learned

---

## Appendix

### Useful AWS CLI Commands

```bash
# Get DMS task status
aws dms describe-replication-tasks \
  --filters Name=replication-task-arn,Values=<TASK_ARN>

# Get DMS task statistics
aws dms describe-table-statistics \
  --replication-task-arn <TASK_ARN>

# List Step Functions executions
aws stepfunctions list-executions \
  --state-machine-arn <STATE_MACHINE_ARN> \
  --max-results 20

# Get execution details
aws stepfunctions describe-execution \
  --execution-arn <EXECUTION_ARN>

# Manually trigger Step Functions
aws stepfunctions start-execution \
  --state-machine-arn <STATE_MACHINE_ARN> \
  --input '{"action":"stop"}'

# Check Lambda logs
aws logs tail /aws/lambda/DMSController --follow

# Check CloudWatch alarm state
aws cloudwatch describe-alarms \
  --alarm-names OnPremDB-HighLoad OnPremDB-LowLoad

# Publish test metric
aws cloudwatch put-metric-data \
  --namespace Custom/OnPremDB \
  --metric-name ActiveConnections \
  --value 150 \
  --dimensions DatabaseInstance=prod-db-01,Environment=production
```

### Contact Information

**AWS Support**:
- Console: https://console.aws.amazon.com/support
- Phone: [Your AWS Support Phone Number]
- Priority: Use "Urgent" for production issues

**Internal Teams**:
- Database Team: [Contact Info]
- Network Team: [Contact Info]
- Infrastructure Team: [Contact Info]
- On-Call Engineer: [PagerDuty/Oncall System]

### Related Documentation

- [Deployment Guide](DEPLOYMENT.md)
- [Architecture Overview](../README.md)
- [Step Functions State Machine](../infrastructure/step_functions/README.md)
- [Terraform Configuration](../infrastructure/terraform/README.md)

---

**Document Version**: 1.0  
**Last Updated**: 2025-11-30  
**Maintained By**: Infrastructure Team
