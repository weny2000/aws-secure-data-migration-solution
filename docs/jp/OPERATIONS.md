# 運用ランブック

このランブックは、AWS DMS Load-Aware Migrationシステムを管理するための運用手順を提供します。

## 目次

1. [日常運用](#日常運用)
2. [監視ダッシュボードのセットアップ](#監視ダッシュボードのセットアップ)
3. [アラートへの対応](#アラートへの対応)
4. [メンテナンス手順](#メンテナンス手順)
5. [パフォーマンスチューニング](#パフォーマンスチューニング)
6. [緊急手順](#緊急手順)

---

## 日常運用

### 朝のヘルスチェック（15分）

**1. システムステータスの確認**

```bash
# Check DMS Task Status
aws dms describe-replication-tasks \
  --filters Name=replication-task-arn,Values=<TASK_ARN> \
  --query 'ReplicationTasks[0].[Status,ReplicationTaskStats]'

# Expected: Status should be 'running' or 'stopped' (not 'failed')
```

**2. レプリケーションメトリクスのレビュー**

- CloudWatchダッシュボードに移動（[監視ダッシュボードのセットアップ](#監視ダッシュボードのセットアップ)を参照）
- 主要メトリクスを確認：
  - **Replication Lag**: アクティブなレプリケーション中は5分未満であるべき
  - **CDC Latency**: 60秒未満であるべき
  - **Tables in Error State**: 0であるべき
  - **Full Load Progress**: （初期ロード後）100%であるべき

**3. 監視エージェントの確認**

```bash
# SSH to on-premises monitoring server
ssh monitoring@<on-prem-server>

# Check monitoring agent status
systemctl status dms-monitoring-agent

# Verify recent metric publications (check logs)
tail -n 50 /var/log/dms-monitoring-agent/agent.log | grep "Metrics published successfully"
```

**4. CloudWatch Alarmsのレビュー**

- ALARM状態のアラームを確認
- パターンのアラーム履歴をレビュー（頻繁なフラッピングはしきい値調整が必要であることを示す）

**5. VPNトンネルヘルスの確認**

```bash
# Check VPN connection status
aws ec2 describe-vpn-connections \
  --vpn-connection-ids <VPN_CONNECTION_ID> \
  --query 'VpnConnections[0].VgwTelemetry'

# Expected: Both tunnels should show Status='UP'
```

**6. Step Functions実行のレビュー**

```bash
# List recent executions
aws stepfunctions list-executions \
  --state-machine-arn <STATE_MACHINE_ARN> \
  --max-results 10

# Check for any FAILED executions
```

### 週次タスク

**1. レプリケーションパフォーマンストレンドのレビュー**
- 過去1週間のレプリケーションラグトレンドを分析
- ピーク負荷期間を特定し、DMSタスクが適切に一時停止されたことを確認
- Lambda呼び出しパターンとエラー率をレビュー

**2. データ整合性の確認**
- ソースとターゲットデータベースで行数検証クエリを実行
- ソースとターゲット間の重要なテーブルのチェックサムを比較
- 不一致があれば調査のためにドキュメント化

**3. コストのレビュー**
- DMS、Lambda、データ転送コストについてAWS Cost Explorerを確認
- コストが予想予算内であることを確認
- 最適化の機会を特定

**4. ドキュメントの更新**
- 週中に行われた設定変更をドキュメント化
- インシデントから学んだ教訓でランブックを更新
- 観察されたパターンに基づいてアラームしきい値をレビューおよび更新

### 月次タスク

**1. セキュリティレビュー**
- 最小権限コンプライアンスのためのIAMポリシーをレビュー
- 疑わしいアクティビティについてCloudWatch Logsを監査
- VPN暗号化証明書が間もなく期限切れにならないことを確認

**2. キャパシティプランニング**
- DMSインスタンスの使用率（CPU、メモリ、ストレージ）をレビュー
- インスタンスサイジングが適切かどうかを評価
- 移行ワークロードが増加する場合のスケーリングを計画

**3. バックアップの検証**
- IaC設定がバージョン管理にコミットされていることを確認
- バックアップからのLambda関数の復元をテスト
- ディザスタリカバリ手順のドキュメントが最新であることを検証


---

## 監視ダッシュボードのセットアップ

### CloudWatchダッシュボードの作成

**1. カスタムダッシュボードの作成**

CloudWatchコンソール → ダッシュボード → ダッシュボードの作成に移動

**2. DMSレプリケーションメトリクスの追加**

以下のウィジェットを追加：

**ウィジェット1: DMSタスクステータス**
- メトリクス: `AWS/DMS` → `CDCLatencySource`
- 統計: Average
- 期間: 1分
- ディメンション: ReplicationTaskIdentifier=<your-task-id>

**ウィジェット2: レプリケーションラグ**
- メトリクス: `AWS/DMS` → `CDCLatencyTarget`
- 統計: Average
- 期間: 1分
- ディメンション: ReplicationTaskIdentifier=<your-task-id>

**ウィジェット3: Full Load進捗**
- メトリクス: `AWS/DMS` → `FullLoadThroughputRowsSource`
- 統計: Sum
- 期間: 5分
- ディメンション: ReplicationTaskIdentifier=<your-task-id>

**ウィジェット4: エラー状態のテーブル**
- メトリクス: `AWS/DMS` → `FullLoadThroughputRowsTarget`
- 統計: Sum
- 期間: 5分
- ディメンション: ReplicationTaskIdentifier=<your-task-id>

**3. カスタム監視エージェントメトリクスの追加**

**ウィジェット5: ソースデータベースアクティブ接続数**
- メトリクス: `Custom/OnPremDB` → `ActiveConnections`
- 統計: Average
- 期間: 1分
- ディメンション: DatabaseInstance=<your-db-instance>、Environment=production
- 高/低しきい値の水平アノテーションを追加

**ウィジェット6: ソースデータベースCPU使用率**
- メトリクス: `Custom/OnPremDB` → `CPUUtilization`
- 統計: Average
- 期間: 1分
- ディメンション: DatabaseInstance=<your-db-instance>、Environment=production

**4. Lambdaメトリクスの追加**

**ウィジェット7: DMS Controller呼び出し**
- メトリクス: `AWS/Lambda` → `Invocations`
- 統計: Sum
- 期間: 5分
- ディメンション: FunctionName=DMSController

**ウィジェット8: DMS Controllerエラー**
- メトリクス: `AWS/Lambda` → `Errors`
- 統計: Sum
- 期間: 5分
- ディメンション: FunctionName=DMSController

**ウィジェット9: Lambda実行時間**
- メトリクス: `AWS/Lambda` → `Duration`
- 統計: Average
- 期間: 5分
- ディメンション: FunctionName=DMSController

**5. Step Functionsメトリクスの追加**

**ウィジェット10: State Machine実行**
- メトリクス: `AWS/States` → `ExecutionsStarted`
- 統計: Sum
- 期間: 5分
- ディメンション: StateMachineArn=<your-state-machine-arn>

**ウィジェット11: State Machine失敗**
- メトリクス: `AWS/States` → `ExecutionsFailed`
- 統計: Sum
- 期間: 5分
- ディメンション: StateMachineArn=<your-state-machine-arn>

**6. VPNメトリクスの追加**

**ウィジェット12: VPNトンネルステータス**
- メトリクス: `AWS/VPN` → `TunnelState`
- 統計: Maximum
- 期間: 1分
- ディメンション: VpnId=<your-vpn-id>

**ウィジェット13: VPNデータ入出力**
- メトリクス: `AWS/VPN` → `TunnelDataIn`、`TunnelDataOut`
- 統計: Sum
- 期間: 5分
- ディメンション: VpnId=<your-vpn-id>

**7. ダッシュボードの保存**

ダッシュボードを次の名前で保存: `DMS-LoadAware-Migration-Dashboard`

### ダッシュボードアラートのセットアップ

重要なメトリクスのCloudWatch Alarmsを設定：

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

## アラートへの対応

### 高負荷アラームがトリガーされた場合

**意味**: ソースデータベースの負荷がしきい値を超えた。DMSタスクは一時停止すべき

**期待されるシステム動作**:
1. HighLoadAlarmがトリガー
2. Control SNS TopicにSNSメッセージが送信される
3. Step Functions State Machineが開始
4. DMS Controller Lambdaがaction='stop'で呼び出される
5. DMSタスクが'stopped'状態に遷移

**確認手順**:
1. DMSタスクステータスを確認: 2〜3分以内に'stopped'に遷移すべき
2. Step Functions実行をレビュー: 正常完了を表示すべき
3. ソースデータベース負荷を監視: 安定化または減少すべき

**DMSタスクが停止しない場合**:
1. Step Functions実行のエラーを確認
2. CloudWatch LogsでLambdaログをレビュー
3. DMSタスクが遷移状態（'stopping'、'starting'）でないことを確認
4. タスクがスタックしている場合、AWSコンソールまたはCLIで手動停止：
   ```bash
   aws dms stop-replication-task --replication-task-arn <TASK_ARN>
   ```

### 低負荷アラームがトリガーされた場合

**意味**: ソースデータベースの負荷がしきい値を下回った。DMSタスクは再開すべき

**期待されるシステム動作**:
1. LowLoadAlarmがトリガー
2. Control SNS TopicにSNSメッセージが送信される
3. Step Functions State Machineが開始
4. DMS Controller Lambdaがaction='start'で呼び出される
5. DMSタスクが'running'状態に遷移

**確認手順**:
1. DMSタスクステータスを確認: 2〜3分以内に'running'に遷移すべき
2. レプリケーションが再開されることを確認: CDCレイテンシメトリクスを確認
3. レプリケーションラグを監視: 減少を開始すべき

**DMSタスクが開始しない場合**:
1. Step Functions実行のエラーを確認
2. エラーの詳細についてLambdaログをレビュー
3. DMSタスクが'stopped'または'ready'状態であることを確認
4. タスクが'failed'状態の場合、DMSタスクログを調査
5. 必要に応じて手動開始：
   ```bash
   aws dms start-replication-task \
     --replication-task-arn <TASK_ARN> \
     --start-replication-task-type resume-processing
   ```

### 管理者アラート: DMS制御操作が失敗

**意味**: Step Functionsがすべてのリトライ試行を使い果たした。手動介入が必要

**即座のアクション**:
1. エラーの詳細（errorType、errorMessage）についてアラートメッセージを確認
2. AWSコンソールでStep Functions実行履歴をレビュー
3. DMSタスクの現在の状態を確認：
   ```bash
   aws dms describe-replication-tasks \
     --filters Name=replication-task-arn,Values=<TASK_ARN>
   ```

**一般的な障害シナリオ**:

**シナリオ1: InvalidResourceStateException**
- **原因**: タスクが遷移状態（'stopping'、'starting'）にある
- **解決**: タスクが安定状態に達するまで5〜10分待ってから、手動で操作を再試行
- **予防**: Step Functionsのリトライバックオフ間隔を増やす

**シナリオ2: ResourceNotFoundException**
- **原因**: DMSタスクが削除されたか、ARNが正しくない
- **解決**: タスクが存在することを確認し、ARNが変更された場合はLambda環境変数を更新
- **予防**: DMSタスク削除イベント用のCloudWatchアラームを実装

**シナリオ3: AccessDeniedException**
- **原因**: Lambda IAMロールに必要な権限がない
- **解決**: Lambda実行ロールのIAMポリシーをレビューおよび更新
- **予防**: 定期的なIAMポリシー監査

### VPNトンネルダウンアラート

**意味**: オンプレミスデータセンターへのVPN接続がダウンしている

**即座のアクション**:
1. VPNトンネルステータスを確認：
   ```bash
   aws ec2 describe-vpn-connections --vpn-connection-ids <VPN_CONNECTION_ID>
   ```
2. オンプレミスVPNデバイスのステータスを確認
3. エラーメッセージについてVPNトンネルログをレビュー

**影響**:
- DMSレプリケーションが失敗する（ソースデータベースに到達できない）
- 監視エージェントがCloudWatchにメトリクスを公開できない

**解決手順**:
1. オンプレミスファイアウォールルールを確認
2. VPNデバイス設定を確認（事前共有キー、IPアドレス）
3. オンプレミスからAWSへのネットワーク接続をテスト
4. 1つのトンネルがダウンしているが、もう1つがアップしている場合、トラフィックは自動的にフェイルオーバーすべき
5. 両方のトンネルがダウンしている場合、ネットワークチームとAWSサポートに連絡

**リカバリ検証**:
1. 両方のVPNトンネルがStatus='UP'を表示することを確認
2. DMSインスタンスからソースデータベースへの接続をテスト
3. VPN停止中に失敗した場合、DMSタスクを再起動
4. 監視エージェントがメトリクス公開を再開することを確認


### 監視エージェント障害

**意味**: 監視エージェントがメトリクスの公開を停止した

**検出**:
- `Custom/OnPremDB`メトリクスに最近のデータポイントがない
- CloudWatchアラーム: `MonitoringAgent-NoData`

**トラブルシューティング手順**:
1. 監視サーバーにSSHでログインし、エージェントステータスを確認：
   ```bash
   systemctl status dms-monitoring-agent
   ```
2. エージェントログをレビュー：
   ```bash
   tail -n 100 /var/log/dms-monitoring-agent/agent.log
   ```
3. 一般的な問題：
   - データベース接続失敗: データベース認証情報を確認
   - CloudWatch APIスロットリング: ログでThrottlingExceptionを確認
   - ネットワーク接続: VPNトンネルがアップしていることを確認

**解決**:
1. 監視エージェントを再起動：
   ```bash
   systemctl restart dms-monitoring-agent
   ```
2. 2〜3分以内にメトリクスの公開が再開されることを確認
3. 問題が続く場合、データベース接続とAWS認証情報を確認

### レプリケーションラグがしきい値を超過

**意味**: ターゲットデータベースがソースデータベースに遅れている

**許容可能なラグ**:
- アクティブなレプリケーション中: 5分未満
- 高負荷一時停止中: ラグは増加する（予想される）

**トラブルシューティング**:
1. DMSタスクが実行中であることを確認：
   ```bash
   aws dms describe-replication-tasks --filters Name=replication-task-arn,Values=<TASK_ARN>
   ```
2. ボトルネックについてDMSタスク統計をレビュー
3. ターゲットデータベースのパフォーマンスを確認（CPU、IOPS、接続数）
4. DMSインスタンスの使用率をレビュー

**解決**:
- ターゲットデータベースがボトルネックの場合: RDSインスタンスをスケールアップ
- DMSインスタンスがボトルネックの場合: DMSインスタンスサイズを増やす
- ネットワークがボトルネックの場合: VPN帯域幅使用率を確認
- DMSタスク設定を調整（バッチサイズ、コミットレート）

---

## メンテナンス手順

### DMSインスタンスの更新

**更新のタイミング**:
- AWSが重要なセキュリティパッチをリリースした場合
- パフォーマンス問題でインスタンスサイズの変更が必要な場合
- ストレージ容量の増加が必要な場合

**更新前チェックリスト**:
1. 低負荷期間中にメンテナンスウィンドウをスケジュール
2. 計画されたダウンタイムについて関係者に通知
3. 現在のDMSタスク設定のスナップショットを取得
4. 現在のレプリケーションラグベースラインをドキュメント化
5. ロールバック手順を確認

**更新手順**:

**オプション1: 既存インスタンスの変更（ダウンタイムが必要）**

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

**オプション2: Blue-Greenデプロイ（最小限のダウンタイム）**

1. 更新された設定で新しいDMSインスタンスを作成
2. 同じデータベースを指す新しいエンドポイントを作成
3. 同じ設定で新しいタスクを作成
4. 新しいタスクを開始してレプリケーションを確認
5. 新しいタスクARNを指すようにLambda環境変数を更新
6. 24時間監視
7. 古いDMSインスタンスとタスクを削除

**更新後の検証**:
1. DMSタスクステータスが'running'であることを確認
2. レプリケーションラグがベースラインに戻ることを確認
3. CloudWatch Logsでエラーを監視
4. 監視とアラートがまだ機能していることを確認
5. データ検証クエリを実行

### Lambda関数の更新

**更新のタイミング**:
- DMS Controllerロジックのバグ修正
- 新機能または機能拡張
- 依存関係のセキュリティパッチ

**更新手順**:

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

**ロールバック手順**:
```bash
# Point alias back to previous version
aws lambda update-alias \
  --function-name DMSController \
  --name production \
  --function-version <PREVIOUS_VERSION>
```


### Step Functions State Machineの更新

**更新のタイミング**:
- リトライロジックパラメータの変更
- 新しいエラーハンドリング状態の追加
- 通知動作の変更

**更新手順**:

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

**注意**: State Machine定義の更新は、現在実行中の実行には影響しません。

### 監視エージェントの更新

**更新のタイミング**:
- 収集する新しいメトリクスの追加
- メトリクス収集ロジックのバグ修正
- データベース接続ロジックの更新

**更新手順**:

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

**ロールバック手順**:
```bash
sudo systemctl stop dms-monitoring-agent
sudo cp /opt/dms-monitoring-agent/agent.py.backup /opt/dms-monitoring-agent/agent.py
sudo systemctl start dms-monitoring-agent
```

### CloudWatch Alarmしきい値のチューニング

**チューニングのタイミング**:
- 頻繁な誤検知（アラームフラッピング）
- アラームが必要なときにトリガーされない
- ビジネス要件の変更

**チューニングプロセス**:

1. **履歴データの分析**:
   - 2〜4週間のメトリクスデータをレビュー
   - 通常の動作範囲を特定
   - ピーク負荷パターンを特定

2. **新しいしきい値の計算**:
   - 高負荷しきい値: 観察された最大接続数の70〜80%
   - 低負荷しきい値: 観察された最大接続数の20〜30%
   - フラッピングを防ぐために、しきい値間に十分なギャップを確保

3. **アラームの更新**:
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

4. **1週間監視**:
   - アラームトリガー頻度を追跡
   - DMSタスクの一時停止/再開動作が適切であることを確認
   - 必要に応じて調整

### データベース認証情報のローテーション

**頻度**: 90日ごと（推奨）

**手順**:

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

## パフォーマンスチューニング

### DMSタスクパフォーマンスの最適化

**パフォーマンス低下の症状**:
- レプリケーションラグが常に5分以上
- Full Loadが予想より長くかかる
- DMSインスタンスのCPU/メモリ使用率が高い

**チューニングパラメータ**:

**1. Batch Apply設定**

DMSタスク設定を編集：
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

- DMSインスタンスに利用可能なメモリがある場合、`BatchApplyMemoryLimit`を増やす
- より良いスループットのために`MinTransactionSize`を増やす（ただしレイテンシは高くなる）
- ターゲットデータベースのパフォーマンスに基づいて`CommitTimeout`を調整

**2. Full Load設定**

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

- 並列ロードのために`MaxFullLoadSubTasks`を増やす（最大16）
- より高速なバルクロードのために`CommitRate`を増やす
- より高速な準備のために`DROP_AND_CREATE`の代わりに`TRUNCATE_BEFORE_LOAD`を使用

**3. LOB処理**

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

- LOBが通常小さい場合は`LimitedSizeLobMode`を使用
- データ内の実際のLOBサイズに基づいて`LobMaxSize`を調整
- 大きなLOBでより良いパフォーマンスを得るために`LobChunkSize`を増やす

**4. Parallel Apply**

```json
{
  "ChangeProcessingTuning": {
    "ParallelApplyThreads": 4,
    "ParallelApplyBufferSize": 100
  }
}
```

- ターゲットデータベースが同時書き込みを処理できる場合、`ParallelApplyThreads`を増やす
- ロック競合についてターゲットデータベースを監視


### DMSインスタンスのサイジング

**現在のインスタンスパフォーマンス指標**:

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

**サイジングガイドライン**:

| ワークロード | インスタンスクラス | vCPU | メモリ | ユースケース |
|----------|---------------|------|--------|----------|
| 小規模 | dms.t3.medium | 2 | 4 GB | 10テーブル未満、低変更率 |
| 中規模 | dms.r5.large | 2 | 16 GB | 10〜50テーブル、中程度の変更率 |
| 大規模 | dms.r5.xlarge | 4 | 32 GB | 50〜100テーブル、高変更率 |
| 特大 | dms.r5.2xlarge | 8 | 64 GB | 100テーブル以上、非常に高い変更率 |

**スケールアップのタイミング**:
- CPU使用率が常に80%以上
- メモリ使用率が85%以上
- チューニングにもかかわらずレプリケーションラグが増加
- リソース制約によるタスク失敗が頻繁

**スケールダウンのタイミング**:
- CPU使用率が常に30%未満
- メモリ使用率が40%未満
- 初期Full Load後のコスト最適化が必要

### ターゲットデータベースのパフォーマンス

**RDS/Auroraの最適化**:

1. **Performance Insightsの有効化**:
   - 遅いクエリとボトルネックを特定
   - 待機イベントを監視

2. **接続プールの調整**:
   - DMSタスク用に十分な接続を確保
   - `DatabaseConnections`メトリクスを監視

3. **書き込みパフォーマンスの最適化**:
   - io1/io2ボリュームのIOPSを増やす
   - より良い書き込みスケーラビリティのためにAuroraの使用を検討
   - Full Load中は不要なインデックスを無効化

4. **パラメータチューニング**:
   ```sql
   -- PostgreSQL
   SET synchronous_commit = OFF;  -- For better write performance (use with caution)
   SET wal_buffers = '16MB';
   
   -- MySQL
   SET innodb_flush_log_at_trx_commit = 2;  -- For better write performance
   SET innodb_buffer_pool_size = <75% of instance memory>;
   ```

### ネットワークパフォーマンス

**VPN帯域幅の最適化**:

1. **VPNスループットの監視**:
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

2. **必要に応じてVPNをアップグレード**:
   - 標準VPN: トンネルあたり最大1.25 Gbps
   - AWS Transit Gateway: 集約で最大50 Gbps
   - 一貫した高帯域幅にはAWS Direct Connectを検討

3. **圧縮**:
   - ネットワークがボトルネックの場合、DMSタスク設定で圧縮を有効化
   - CPUと帯域幅のトレードオフ

### 監視エージェントのパフォーマンス

**メトリクス収集の最適化**:

1. **収集頻度の調整**:
   - デフォルト: 60秒
   - 高頻度監視: 30秒（CloudWatchコストが増加）
   - 低頻度監視: 120秒（応答性が低下）

2. **データベースクエリの最適化**:
   ```sql
   -- PostgreSQL: Fast connection count
   SELECT count(*) FROM pg_stat_activity WHERE state = 'active';
   
   -- MySQL: Fast connection count
   SELECT count(*) FROM information_schema.processlist WHERE command != 'Sleep';
   ```

3. **CloudWatch API呼び出しのバッチ処理**:
   - 単一のPutMetricData呼び出しで複数のメトリクスを公開
   - API呼び出しコストとレイテンシを削減

---

## 緊急手順

### システム全体の障害

**シナリオ**: 複数のコンポーネントが同時に障害

**即座のアクション**:

1. **影響の評価**:
   - ソースデータベースにアクセス可能か？
   - ターゲットデータベースにアクセス可能か？
   - VPN接続はアップしているか？
   - AWSサービスは運用中か？（AWS Service Health Dashboardを確認）

2. **ソースデータベースの安定化**:
   - DMSがソースデータベースに問題を引き起こしている場合、手動でDMSタスクを停止：
     ```bash
     aws dms stop-replication-task --replication-task-arn <TASK_ARN>
     ```
   - ソースデータベースが通常の動作に戻ることを確認
   - レプリケーションが一時停止されたことをアプリケーションチームに通知

3. **コンポーネントのトリアージ**:
   - すべてのコンポーネントのCloudWatch Logsを確認
   - Step Functions実行履歴をレビュー
   - CloudWatchでDMSタスクログを確認

4. **エスカレーション**:
   - AWSサービスの問題の場合: AWSサポートケースを開く（優先度: 緊急）
   - インフラストラクチャの問題の場合: インフラストラクチャチームに連絡
   - アプリケーションの問題の場合: 開発チームに連絡

### DMSタスクが失敗状態

**シナリオ**: DMSタスクがStatus='failed'を表示

**診断**:

```bash
# Get detailed task status
aws dms describe-replication-tasks \
  --filters Name=replication-task-arn,Values=<TASK_ARN> \
  --query 'ReplicationTasks[0].[Status,StopReason,ReplicationTaskStats]'

# Check task logs
aws logs tail /aws/dms/<TASK_ID> --follow
```

**一般的な障害原因**:

**1. ソース/ターゲットエンドポイント接続失敗**
- **症状**: ログに「Failed to connect to endpoint」
- **解決**:
  ```bash
  # Test endpoint connectivity
  aws dms test-connection \
    --replication-instance-arn <INSTANCE_ARN> \
    --endpoint-arn <ENDPOINT_ARN>
  
  # If VPN issue, verify tunnel status
  # If credentials issue, verify database credentials
  # If network issue, check security groups and NACLs
  ```

**2. テーブルエラー**
- **症状**: 特定のテーブルがエラー状態
- **解決**:
  ```bash
  # Reload specific table
  aws dms reload-tables \
    --replication-task-arn <TASK_ARN> \
    --tables-to-reload '[{"SchemaName":"public","TableName":"users"}]'
  ```

**3. ストレージ不足**
- **症状**: ログに「Insufficient storage」
- **解決**:
  ```bash
  # Increase DMS instance storage
  aws dms modify-replication-instance \
    --replication-instance-arn <INSTANCE_ARN> \
    --allocated-storage 200 \
    --apply-immediately
  ```

**4. トランザクションログが満杯**
- **症状**: 「Transaction log full」または「Cannot read from log」
- **解決**:
  - ソースデータベースのトランザクションログスペースを確認
  - ソースデータベースのトランザクションログサイズを増やす
  - トランザクションログバックアップが実行されていることを確認

**リカバリ手順**:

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


### データ不整合の検出

**シナリオ**: ソースとターゲット間で行数またはチェックサムが一致しない

**即座のアクション**:

1. **さらなるレプリケーションを停止**:
   ```bash
   aws dms stop-replication-task --replication-task-arn <TASK_ARN>
   ```

2. **不整合のドキュメント化**:
   - 影響を受けたテーブルを記録
   - 行数の差異をドキュメント化
   - サンプルデータの不一致をキャプチャ

3. **根本原因の特定**:
   - レプリケーション中のエラーについてDMSタスクログを確認
   - テーブルマッピングと変換ルールをレビュー
   - データ型の非互換性を確認

4. **修復オプション**:

   **オプションA: 影響を受けたテーブルの再ロード**
   ```bash
   aws dms reload-tables \
     --replication-task-arn <TASK_ARN> \
     --tables-to-reload '[
       {"SchemaName":"public","TableName":"table1"},
       {"SchemaName":"public","TableName":"table2"}
     ]'
   ```

   **オプションB: 完全な再ロード**
   ```bash
   # Delete and recreate task with fresh full load
   aws dms delete-replication-task --replication-task-arn <TASK_ARN>
   # Recreate task using Terraform or CloudFormation
   terraform apply
   ```

   **オプションC: 手動データ同期**
   - ソースから欠落/不正確な行をエクスポート
   - ターゲットデータベースにインポート
   - CDCレプリケーションを再開

5. **検証**:
   - 影響を受けたすべてのテーブルで検証クエリを実行
   - 24時間レプリケーションを監視
   - インシデントと根本原因をドキュメント化

### VPN完全停止

**シナリオ**: 両方のVPNトンネルがダウン

**即座の影響**:
- DMSレプリケーションがソースデータベースに到達できない
- 監視エージェントがメトリクスを公開できない
- すべてのレプリケーションが停止

**緊急アクション**:

1. **関係者への通知**:
   - レプリケーションがダウンしていることをアプリケーションチームにアラート
   - 復旧までの推定時間を提供

2. **ネットワークチームとの連携**:
   - VPN接続のトラブルシューティング
   - オンプレミスVPNデバイスを確認
   - AWS VPN設定を確認

3. **一時的な回避策**（緊急の場合）:
   - 利用可能な場合、一時的なDirect Connectを検討
   - SSLを使用した一時的な公開エンドポイントを検討（セキュリティリスク - 注意して使用）

4. **ソースデータベースの監視**:
   - 停止中にトランザクションログが満杯にならないことを確認
   - ログ保持期間を増やす必要がある場合がある

**リカバリ手順**:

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

### Lambda関数が繰り返し失敗

**シナリオ**: DMS Controller Lambdaがすべての呼び出しで失敗

**診断**:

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

**一般的な問題**:

**1. IAM権限拒否**
- **修正**: 必要なDMS権限でLambda実行ロールを更新
- **一時的な回避策**: CLI経由でDMSタスクを手動制御

**2. タイムアウト**
- **修正**: Lambdaタイムアウトを増やす（デフォルト3秒、30秒に増やす）
  ```bash
  aws lambda update-function-configuration \
    --function-name DMSController \
    --timeout 30
  ```

**3. 無効な環境変数**
- **修正**: DMS_TASK_ARN環境変数が正しいことを確認
  ```bash
  aws lambda update-function-configuration \
    --function-name DMSController \
    --environment Variables={DMS_TASK_ARN=<CORRECT_ARN>}
  ```

**緊急バイパス**:

Lambdaを迅速に修正できない場合、DMSタスクを手動制御：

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

### ソースデータベースが極度の負荷下

**シナリオ**: DMSタスクが停止しているにもかかわらず、ソースデータベースが重大に過負荷

**即座のアクション**:

1. **DMSタスクが停止していることを確認**:
   ```bash
   aws dms describe-replication-tasks \
     --filters Name=replication-task-arn,Values=<TASK_ARN> \
     --query 'ReplicationTasks[0].Status'
   ```

2. **他の負荷ソースを確認**:
   - ソースデータベースのアクティブ接続をレビュー
   - 長時間実行されているクエリを特定
   - アプリケーションの問題を確認

3. **緊急負荷削減**:
   - アプリケーションチームと協力して負荷を削減
   - 利用可能な場合、リードレプリカのオフロードを検討
   - 重要でないバッチジョブを一時的に無効化

4. **アラームしきい値の調整**:
   - 現在のしきい値が積極的すぎる場合、一時的に高負荷しきい値を増やす
   - これにより、DMSがより早く一時停止できるようになる

### ターゲットデータベース障害

**シナリオ**: RDS/Auroraターゲットデータベースが利用不可

**即座の影響**:
- DMSタスクが失敗
- レプリケーションが停止
- ソーストランザクションログにデータが蓄積

**緊急アクション**:

1. **RDSステータスの確認**:
   ```bash
   aws rds describe-db-instances \
     --db-instance-identifier <TARGET_DB_ID> \
     --query 'DBInstances[0].[DBInstanceStatus,PendingModifiedValues]'
   ```

2. **RDSがメンテナンス中の場合**:
   - メンテナンスが完了するまで待つ
   - DMSは自動的にリトライする

3. **RDSが失敗した場合**:
   - 失敗理由についてRDSイベントを確認
   - 必要に応じてスナップショットから復元
   - AWSサポートケースを開く

4. **ソースデータベースの保護**:
   - トランザクションログスペースを監視
   - 一時的にトランザクションログ保持を無効にする必要がある場合がある
   - DBAチームと調整

**リカバリ**:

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


### ディザスタリカバリ - リージョン全体の障害

**シナリオ**: DMSインフラストラクチャをホストしているAWSリージョンが利用不可

**準備**（事前に実施すべき）:
- IaC設定をバージョン管理で維持
- 手動フェイルオーバー手順をドキュメント化
- すべての設定パラメータのリストを維持
- ソースデータベースの定期的なバックアップ

**リカバリ手順**:

1. **状況の評価**:
   - AWS Service Health Dashboardを確認
   - 停止が一時的か長期的かを判断

2. **長期停止の場合**:
   - Terraformを使用して代替リージョンにインフラストラクチャをデプロイ
   - 新しいリージョンを指すようにVPN設定を更新
   - 新しいFull LoadでDMSタスクを再作成
   - 監視エージェントのCloudWatchリージョン設定を更新

3. **コミュニケーション**:
   - 関係者にリカバリタイムラインを通知
   - 定期的なステータス更新を提供
   - 学んだ教訓をドキュメント化

---

## 付録

### 便利なAWS CLIコマンド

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

### 連絡先情報

**AWSサポート**:
- コンソール: https://console.aws.amazon.com/support
- 電話: [Your AWS Support Phone Number]
- 優先度: 本番環境の問題には「緊急」を使用

**社内チーム**:
- データベースチーム: [Contact Info]
- ネットワークチーム: [Contact Info]
- インフラストラクチャチーム: [Contact Info]
- オンコールエンジニア: [PagerDuty/Oncall System]

### 関連ドキュメント

- [デプロイメントガイド](DEPLOYMENT.md)
- [アーキテクチャ概要](../README.md)
- [Step Functions State Machine](../infrastructure/step_functions/README.md)
- [Terraform設定](../infrastructure/terraform/README.md)

---

**ドキュメントバージョン**: 1.0  
**最終更新日**: 2025-11-30  
**管理者**: インフラストラクチャチーム
