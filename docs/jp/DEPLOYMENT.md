# デプロイメントガイド

このガイドは、AWS DMS Load-Aware Migrationシステムをデプロイするための段階的な手順を提供します。

## 目次

1. [前提条件](#前提条件)
2. [デプロイ前チェックリスト](#デプロイ前チェックリスト)
3. [デプロイ手順](#デプロイ手順)
4. [デプロイ後の設定](#デプロイ後の設定)
5. [検証](#検証)
6. [ロールバック手順](#ロールバック手順)

## 前提条件

### AWSアカウント要件

- 以下を作成する管理者アクセスまたは権限を持つAWSアカウント:
  - VPC、サブネット、ルートテーブル、インターネットゲートウェイ、NATゲートウェイ
  - VPN Gateway、Customer Gateway、VPN Connection
  - DMS Replication Instance、エンドポイント、タスク
  - Lambda Functions
  - Step Functions State Machines
  - CloudWatch AlarmsとLog Groups
  - SNS TopicsとSubscriptions
  - IAM RolesとPolicies
  - Secrets Manager Secrets

### ソフトウェア要件

- **Terraform**: バージョン1.0以上
  ```bash
  terraform --version
  ```

- **AWS CLI**: バージョン2.x
  ```bash
  aws --version
  aws configure list  # Verify credentials are configured
  ```

- **Python**: バージョン3.11以上
  ```bash
  python --version
  ```

- **Git**: リポジトリのクローン用
  ```bash
  git --version
  ```

### オンプレミス要件

- **公開IPアドレス**: VPNエンドポイント用の静的公開IP
- **VPNデバイス**: AWS Site-to-Site VPN（IPsec）と互換性のあるデバイス
- **ネットワークアクセス**: ルーティングとファイアウォールルールを設定する能力
- **ソースデータベース**: PostgreSQL、MySQL、Oracle、またはSQL Server
- **監視サーバー**: 監視エージェント用のLinux/Windowsサーバー
  - Python 3.11以上がインストールされていること
  - ソースデータベースへのネットワークアクセス
  - AWS CloudWatch APIへのアウトバウンドHTTPSアクセス

### ネットワーク要件

- **オンプレミスCIDR**: AWS VPC CIDRと重複しないこと（デフォルト: 10.0.0.0/16）
- **ファイアウォールルール**:
  - IPsec VPN用にUDP 500、4500を許可
  - データベースポートを許可（PostgreSQL: 5432、MySQL: 3306など）
  - CloudWatch API用にHTTPS（443）を許可


## デプロイ前チェックリスト

デプロイを開始する前に、以下の情報を収集してください：

### ネットワーク情報

- [ ] オンプレミス公開IPアドレス: `_________________`
- [ ] オンプレミスネットワークCIDR: `_________________`
- [ ] デプロイ用のAWSリージョン: `_________________`
- [ ] VPC CIDRブロック（デフォルト: 10.0.0.0/16）: `_________________`

### ソースデータベース情報

- [ ] データベースエンジン（postgres/mysql/oracle/sqlserver）: `_________________`
- [ ] データベースホスト名/IP: `_________________`
- [ ] データベースポート: `_________________`
- [ ] データベース名: `_________________`
- [ ] データベースユーザー名: `_________________`
- [ ] データベースパスワード: `_________________`
- [ ] 最大接続数: `_________________`

### ターゲットデータベース情報

- [ ] データベースエンジン: `_________________`
- [ ] RDS/Auroraエンドポイント: `_________________`
- [ ] データベースポート: `_________________`
- [ ] データベース名: `_________________`
- [ ] データベースユーザー名: `_________________`
- [ ] データベースパスワード: `_________________`

### 監視設定

- [ ] アラート用の管理者メール: `_________________`
- [ ] 高負荷しきい値（接続数）: `_________________`
- [ ] 低負荷しきい値（接続数）: `_________________`
- [ ] 環境名（prod/staging/dev）: `_________________`

### AWS設定

- [ ] AWSアカウントID: `_________________`
- [ ] AWSリージョン: `_________________`
- [ ] AWS CLIプロファイル名: `_________________`

## デプロイ手順

### ステップ1: リポジトリのクローン

```bash
git clone <repository-url>
cd aws-dms-load-aware-migration
```

### ステップ2: Lambdaデプロイパッケージの準備

Lambda関数は、Terraformデプロイ前に依存関係と共にパッケージ化する必要があります。

**Linux/Macの場合:**
```bash
cd src/lambda/dms_controller
chmod +x package.sh
./package.sh
cd ../../..
```

**Windowsの場合:**
```powershell
cd src\lambda\dms_controller
.\package.ps1
cd ..\..\..
```

これにより、プロジェクトルートディレクトリに`lambda_deployment.zip`が作成されます。

**パッケージの検証:**
```bash
# Linux/Mac
unzip -l lambda_deployment.zip

# Windows
tar -tf lambda_deployment.zip
```

期待される内容:
- `handler.py`
- `boto3/`（およびその他の依存関係）

### ステップ3: Terraform変数の設定

```bash
cd infrastructure/terraform
cp terraform.tfvars.example terraform.tfvars
```

`terraform.tfvars`を編集して設定を行います：

```hcl
# Environment
environment = "prod"  # or "staging", "dev"
aws_region  = "us-east-1"

# Networking
customer_gateway_ip = "203.0.113.1"  # Your public IP
onprem_cidr        = "192.168.0.0/16"  # Your on-premises network

# Source Database (On-Premises)
source_db_engine   = "postgres"  # postgres, mysql, oracle, sqlserver
source_db_host     = "db.example.com"
source_db_port     = 5432
source_db_name     = "production_db"
source_db_username = "dms_user"
source_db_password = "CHANGE_ME"  # Use Secrets Manager in production

# Target Database (AWS RDS/Aurora)
target_db_engine   = "postgres"
target_db_host     = "mydb.cluster-xxxxx.us-east-1.rds.amazonaws.com"
target_db_port     = 5432
target_db_name     = "target_db"
target_db_username = "admin"
target_db_password = "CHANGE_ME"  # Use Secrets Manager in production

# DMS Configuration
dms_instance_class     = "dms.r5.large"  # Adjust based on workload
dms_allocated_storage  = 100  # GB
dms_multi_az          = false  # Set true for production

# Monitoring
admin_email         = "admin@example.com"
high_load_threshold = 210  # 70% of 300 max connections
low_load_threshold  = 90   # 30% of 300 max connections

# Table Mappings (optional - customize as needed)
# See infrastructure/terraform/variables.tf for default
```

**セキュリティのベストプラクティス**: 本番環境では、AWS Secrets Managerを使用してください：

```hcl
# Instead of hardcoding passwords, reference secrets:
source_db_password = data.aws_secretsmanager_secret_version.source_db.secret_string
target_db_password = data.aws_secretsmanager_secret_version.target_db.secret_string
```


### ステップ4: Terraformの初期化

```bash
terraform init
```

期待される出力:
```
Initializing the backend...
Initializing provider plugins...
- Finding hashicorp/aws versions matching "~> 5.0"...
- Installing hashicorp/aws v5.x.x...
Terraform has been successfully initialized!
```

### ステップ5: 設定の検証

```bash
terraform validate
```

期待される出力:
```
Success! The configuration is valid.
```

### ステップ6: 実行計画のレビュー

```bash
terraform plan -out=tfplan
```

計画を注意深くレビューしてください。以下を確認：
- [ ] VPCとサブネットのCIDRブロックが正しい
- [ ] VPN設定がオンプレミスセットアップと一致している
- [ ] データベース接続の詳細が正しい
- [ ] アラームしきい値が適切である
- [ ] IAM権限が最小権限の原則に従っている
- [ ] リソース名に正しい環境プレフィックスが含まれている

**期待されるリソース数**: 約40〜50のリソースが作成されます。

### ステップ7: インフラストラクチャの適用

```bash
terraform apply tfplan
```

プロンプトが表示されたら`yes`と入力します。

**デプロイ時間**: 15〜30分

デプロイは以下を実行します：
1. VPCとネットワーキングの作成（2〜3分）
2. VPN接続の確立（5〜10分）
3. DMS Replication Instanceのプロビジョニング（10〜15分）
4. DMSエンドポイントとタスクの作成（2〜3分）
5. Lambda関数のデプロイ（1分）
6. Step Functions State Machineの作成（1分）
7. CloudWatch AlarmsとSNS Topicsの設定（1〜2分）

**進捗の監視**:
```bash
# In another terminal, watch CloudWatch Logs
aws logs tail /aws/terraform/deployment --follow
```

### ステップ8: Terraform出力の保存

```bash
terraform output > ../../deployment-outputs.txt
terraform output -json > ../../deployment-outputs.json
```

注意すべき重要な出力:
- `dms_replication_task_arn`: Lambda環境変数に必要
- `vpn_connection_id`: VPN設定に必要
- `vpn_tunnel_1_address`、`vpn_tunnel_2_address`: VPNトンネルIP
- `vpn_tunnel_1_preshared_key`、`vpn_tunnel_2_preshared_key`: VPNシークレット（機密）
- `monitoring_agent_access_key_id`、`monitoring_agent_secret_access_key`: エージェント認証情報

## デプロイ後の設定

### ステップ1: オンプレミスVPNの設定

#### 1.1 VPN設定のダウンロード

```bash
aws ec2 describe-vpn-connections \
  --vpn-connection-ids $(terraform output -raw vpn_connection_id) \
  --query 'VpnConnections[0].CustomerGatewayConfiguration' \
  --output text > vpn-config.xml
```

#### 1.2 VPNデバイスの設定

設定はデバイスによって異なります。一般的な手順：

1. **`vpn-config.xml`からトンネル情報を抽出**:
   - トンネル1 IP: `$(terraform output -raw vpn_tunnel_1_address)`
   - トンネル2 IP: `$(terraform output -raw vpn_tunnel_2_address)`
   - 事前共有キー: （Terraform出力から - 機密）

2. **IPsecパラメータの設定**:
   - IKEバージョン: IKEv2（推奨）またはIKEv1
   - 暗号化: AES-256
   - 認証: SHA-256
   - DHグループ: グループ14以上
   - ライフタイム: 28800秒（8時間）

3. **ルーティングの設定**:
   - AWS VPC CIDR（10.0.0.0/16）への静的ルート
   - またはASN 65000（AWS側）を使用したBGP

4. **VPNデバイスに設定を適用**

#### 1.3 VPNトンネルステータスの確認

```bash
aws ec2 describe-vpn-connections \
  --vpn-connection-ids $(terraform output -raw vpn_connection_id) \
  --query 'VpnConnections[0].VgwTelemetry'
```

期待される出力（両方のトンネルがUP）:
```json
[
  {
    "Status": "UP",
    "LastStatusChange": "2025-11-30T10:00:00Z",
    "StatusMessage": "IPSEC IS UP"
  },
  {
    "Status": "UP",
    "LastStatusChange": "2025-11-30T10:00:00Z",
    "StatusMessage": "IPSEC IS UP"
  }
]
```

**トラブルシューティング**: トンネルがDOWNの場合は、[TROUBLESHOOTING.md](TROUBLESHOOTING.md#vpn-connection-issues)を参照してください。


### ステップ2: DMSエンドポイント接続のテスト

```bash
# Test source endpoint
aws dms test-connection \
  --replication-instance-arn $(terraform output -raw dms_replication_instance_arn) \
  --endpoint-arn $(terraform output -raw dms_source_endpoint_arn)

# Test target endpoint
aws dms test-connection \
  --replication-instance-arn $(terraform output -raw dms_replication_instance_arn) \
  --endpoint-arn $(terraform output -raw dms_target_endpoint_arn)
```

2〜3分待ってから、ステータスを確認：
```bash
aws dms describe-connections \
  --filters Name=endpoint-arn,Values=$(terraform output -raw dms_source_endpoint_arn)
```

期待される結果: `"Status": "successful"`

### ステップ3: Admin Alert SNS Topicへのサブスクライブ

```bash
aws sns subscribe \
  --topic-arn $(terraform output -raw admin_alert_sns_topic_arn) \
  --protocol email \
  --notification-endpoint admin@example.com
```

**サブスクリプションの確認**: メールを確認し、確認リンクをクリックしてください。

**追加のサブスクリプション**（オプション）:
```bash
# SMS
aws sns subscribe \
  --topic-arn $(terraform output -raw admin_alert_sns_topic_arn) \
  --protocol sms \
  --notification-endpoint +1234567890

# Slack (via HTTPS endpoint)
aws sns subscribe \
  --topic-arn $(terraform output -raw admin_alert_sns_topic_arn) \
  --protocol https \
  --notification-endpoint https://hooks.slack.com/services/YOUR/WEBHOOK/URL
```

### ステップ4: 監視エージェントのインストール

#### 4.1 オンプレミスサーバーの準備

```bash
# Install Python 3.11+ if not already installed
python3 --version

# Install pip
curl https://bootstrap.pypa.io/get-pip.py -o get-pip.py
python3 get-pip.py
```

#### 4.2 監視エージェントコードのコピー

```bash
# From your deployment machine
scp -r src/monitoring_agent user@monitoring-server:/opt/dms-monitoring/
scp requirements.txt user@monitoring-server:/opt/dms-monitoring/
```

#### 4.3 依存関係のインストール

```bash
# On monitoring server
cd /opt/dms-monitoring
pip3 install -r requirements.txt
```

#### 4.4 AWS認証情報の設定

```bash
# Create credentials file
mkdir -p ~/.aws
cat > ~/.aws/credentials << EOF
[default]
aws_access_key_id = $(terraform output -raw monitoring_agent_access_key_id)
aws_secret_access_key = $(terraform output -raw monitoring_agent_secret_access_key)
EOF

# Set region
cat > ~/.aws/config << EOF
[default]
region = $(terraform output -raw aws_region)
EOF

# Secure credentials
chmod 600 ~/.aws/credentials
chmod 600 ~/.aws/config
```

#### 4.5 監視エージェントの設定

設定ファイルの作成:
```bash
cat > /opt/dms-monitoring/config.ini << EOF
[database]
engine = postgres
host = db.example.com
port = 5432
database = production_db
username = monitoring_user
password = MONITORING_PASSWORD

[cloudwatch]
namespace = Custom/OnPremDB
database_instance = prod-db-01
environment = prod
region = us-east-1

[agent]
collection_interval = 60
max_retries = 3
EOF

# Secure configuration
chmod 600 /opt/dms-monitoring/config.ini
```

#### 4.6 監視エージェントのテスト

```bash
# Run once manually
python3 /opt/dms-monitoring/monitoring_agent/agent.py

# Check CloudWatch for metrics
aws cloudwatch get-metric-statistics \
  --namespace Custom/OnPremDB \
  --metric-name ActiveConnections \
  --dimensions Name=DatabaseInstance,Value=prod-db-01 \
  --start-time $(date -u -d '5 minutes ago' +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 60 \
  --statistics Average
```

#### 4.7 システムサービスとしての設定

**Linux（systemd）の場合**:
```bash
sudo cat > /etc/systemd/system/dms-monitoring.service << EOF
[Unit]
Description=DMS Monitoring Agent
After=network.target

[Service]
Type=simple
User=monitoring
WorkingDirectory=/opt/dms-monitoring
ExecStart=/usr/bin/python3 /opt/dms-monitoring/monitoring_agent/agent.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# Enable and start service
sudo systemctl daemon-reload
sudo systemctl enable dms-monitoring
sudo systemctl start dms-monitoring

# Check status
sudo systemctl status dms-monitoring
```

**Windows（Task Scheduler）の場合**:
```powershell
$action = New-ScheduledTaskAction -Execute "python.exe" -Argument "C:\dms-monitoring\monitoring_agent\agent.py"
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount
Register-ScheduledTask -TaskName "DMS Monitoring Agent" -Action $action -Trigger $trigger -Principal $principal
```


### ステップ5: アラームしきい値の調整

#### 5.1 ベースラインメトリクスの観察

データベースを24〜48時間監視してベースラインを確立：

```bash
# View connection count over time
aws cloudwatch get-metric-statistics \
  --namespace Custom/OnPremDB \
  --metric-name ActiveConnections \
  --dimensions Name=DatabaseInstance,Value=prod-db-01 \
  --start-time $(date -u -d '24 hours ago' +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 3600 \
  --statistics Average,Maximum
```

#### 5.2 しきい値の調整

観察されたパターンに基づいて、アラームしきい値を更新：

```bash
# Update high load alarm
aws cloudwatch put-metric-alarm \
  --alarm-name prod-OnPremDB-HighLoad \
  --comparison-operator GreaterThanThreshold \
  --evaluation-periods 2 \
  --metric-name ActiveConnections \
  --namespace Custom/OnPremDB \
  --period 60 \
  --statistic Average \
  --threshold 250 \
  --alarm-actions $(terraform output -raw control_sns_topic_arn)

# Update low load alarm
aws cloudwatch put-metric-alarm \
  --alarm-name prod-OnPremDB-LowLoad \
  --comparison-operator LessThanThreshold \
  --evaluation-periods 3 \
  --metric-name ActiveConnections \
  --namespace Custom/OnPremDB \
  --period 60 \
  --statistic Average \
  --threshold 100 \
  --alarm-actions $(terraform output -raw control_sns_topic_arn)
```

**推奨しきい値**:
- 高負荷: 最大接続数の70〜80%
- 低負荷: 最大接続数の20〜30%
- 評価期間: 高=2（より速い応答）、低=3（フラッピング回避）

## 検証

### 検証チェックリスト

- [ ] **VPNトンネル**: 両方のトンネルが「UP」ステータスを表示
- [ ] **DMSエンドポイント**: ソースとターゲットの両方が「successful」接続を表示
- [ ] **監視エージェント**: CloudWatchにメトリクスが表示される
- [ ] **CloudWatch Alarms**: アラームが作成され、「OK」または「ALARM」状態にある
- [ ] **SNSサブスクリプション**: メールサブスクリプションが確認済み
- [ ] **Lambda Function**: CloudWatch Logsにエラーがない
- [ ] **Step Functions**: State Machineが正常に作成された

### エンドツーエンドテスト

#### テスト1: 手動Lambda呼び出し

```bash
aws lambda invoke \
  --function-name $(terraform output -raw lambda_function_name) \
  --payload '{"action":"stop"}' \
  response.json

cat response.json
```

期待される結果: `{"statusCode": 200, "status": "stopped", ...}`

#### テスト2: 手動Step Functions実行

```bash
aws stepfunctions start-execution \
  --state-machine-arn $(terraform output -raw state_machine_arn) \
  --input '{"action":"start","source":"manual-test"}'
```

実行ステータスの確認:
```bash
aws stepfunctions describe-execution \
  --execution-arn <execution-arn-from-previous-command>
```

#### テスト3: アラームトリガーワークフロー

アラームをトリガーするために、一時的に高負荷しきい値を下げます：

```bash
# Lower threshold to current connection count - 10
CURRENT=$(aws cloudwatch get-metric-statistics \
  --namespace Custom/OnPremDB \
  --metric-name ActiveConnections \
  --dimensions Name=DatabaseInstance,Value=prod-db-01 \
  --start-time $(date -u -d '5 minutes ago' +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 60 \
  --statistics Average \
  --query 'Datapoints[0].Average' \
  --output text)

aws cloudwatch put-metric-alarm \
  --alarm-name prod-OnPremDB-HighLoad \
  --threshold $(echo "$CURRENT - 10" | bc)
  # ... (other parameters same as before)
```

2〜3分待って確認：
1. アラームが「ALARM」状態に入る
2. Step Functions実行が開始される
3. Lambda関数が実行される
4. DMSタスクが停止する

**テスト後に元のしきい値を復元**してください。

## ロールバック手順

### 完全なロールバック

デプロイが失敗した場合、またはロールバックが必要な場合：

```bash
cd infrastructure/terraform
terraform destroy
```

プロンプトが表示されたら`yes`と入力します。

**警告**: これにより、以下を含むすべてのリソースが削除されます：
- DMS Replication InstanceとTask
- Lambda Functions
- Step Functions State Machine
- CloudWatch Alarms
- SNS Topics
- VPN Connection
- VPCとネットワーキング

**データの安全性**: DMSタスクの削除は、ソースまたはターゲットデータベースに影響しません。

### 部分的なロールバック

特定のリソースを削除するには：

```bash
# Remove specific resource
terraform destroy -target=aws_dms_replication_task.main

# Re-apply to recreate
terraform apply
```

### 監視エージェントのロールバック

```bash
# On monitoring server
sudo systemctl stop dms-monitoring
sudo systemctl disable dms-monitoring
sudo rm /etc/systemd/system/dms-monitoring.service
sudo systemctl daemon-reload
```

## 次のステップ

デプロイが成功した後：

1. **運用ランブックのレビュー**: [docs/OPERATIONS.md](OPERATIONS.md)
2. **監視ダッシュボードのセットアップ**: 主要メトリクス用のCloudWatchダッシュボードを作成
3. **メンテナンスウィンドウのスケジュール**: DMSインスタンスの更新を計画
4. **カスタム設定のドキュメント化**: 標準デプロイからの逸脱を記録
5. **運用チームのトレーニング**: チームがトラブルシューティング手順に精通していることを確認

## サポート

デプロイ中の問題については：
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md)を確認
- エラーメッセージについてCloudWatch Logsをレビュー
- すべての前提条件が満たされていることを確認
- AWS DMSドキュメントを参照
