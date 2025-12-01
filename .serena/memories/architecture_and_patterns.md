# アーキテクチャとデザインパターン

## 全体アーキテクチャ

```
┌─────────────┐
│  Frontend   │ (Next.js)
│  (Browser)  │
└──────┬──────┘
       │ HTTP/SSE
       ▼
┌─────────────┐
│   Agent     │ (FastAPI on ECS)
│   (ECS)     │
└──────┬──────┘
       │
       ├─► DynamoDB (短期記憶)
       │
       ├─► Bedrock (LLM)
       │
       ├─► OpenSearch (長期記憶 - ベクトル検索)
       │
       ├─► Neptune (長期記憶 - グラフDB)
       │
       └─► SQS (メッセージキュー)
              │
              ▼
       ┌─────────────┐
       │   Memory    │ (Batch on ECS)
       │   (ECS)     │
       └──────┬──────┘
              │
              ├─► OpenSearch (ベクトル保存)
              │
              ├─► Neptune (グラフ保存)
              │
              └─► Bedrock (エンティティ抽出)
```

詳細は `/Users/const/sori883/study-ai-memory/アーキテクチャ.drawio` を参照。

## アーキテクチャコンポーネント

### Frontend
- **役割**: ユーザーインターフェース
- **技術**: Next.js 15.5, React 19
- **通信**: Server-Sent Events (SSE) でストリーミング応答を受信
- **デプロイ**: CloudFront + Lambda@Edge (CDKで構築)

### Agent
- **役割**: 対話応答生成
- **技術**: FastAPI, LangGraph, LangChain
- **主な機能**:
  - ユーザーからのメッセージを受信
  - 短期記憶（DynamoDB）から会話履歴を取得
  - 長期記憶（OpenSearch, Neptune）から関連情報を取得
  - Bedrockで応答生成
  - 会話履歴をDynamoDBに保存
  - SQSに会話完了メッセージを送信
- **デプロイ**: ECS on Fargate

### Memory
- **役割**: 長期記憶の保存処理
- **技術**: Python, LangChain, Bedrock
- **主な機能**:
  - SQSから会話完了メッセージを受信
  - 会話履歴をチャンキング
  - OpenSearchにベクトル保存
  - Bedrockでエンティティ抽出
  - Neptuneにグラフ保存
- **デプロイ**: ECS on Fargate（バッチ処理）

### 短期記憶（DynamoDB）
- **役割**: 会話履歴の一時保存
- **キー**: UserId + SessionId
- **保持期間**: セッション単位（ブラウザリロードで新規）
- **実装**: LangChain `DynamoDBChatMessageHistory`

### 長期記憶（OpenSearch）
- **役割**: 会話のベクトル検索
- **インデックス**: conversation-memory
- **メタデータ**: memory_id, user_id, session_id, last_updated_at
- **検索方法**: コサイン類似度（cosinesimil）
- **エンベディング**: Bedrock Titan Embed Text v2
- **実装**: LangChain `OpenSearchVectorSearch`

### 長期記憶（Neptune）
- **役割**: エンティティと関係性のグラフ保存
- **グラフDB**: Neptune (Gremlin)
- **エンティティタイプ**:
  - 概要: topics
  - 関心事: persons, locations, activities, emotions, traits, items, hobbies
- **ノード構造**:
  - User
  - Session
  - Memory
  - Topic (概要エンティティ)
  - Persons, Locations, Activities, Emotions, Traits, Items, Hobbies (関心事エンティティ)
- **エッジ（関係性）**:
  - User → HAS_SESSION → Session
  - Session → HAS_MEMORY → Memory
  - Memory → HAS_TOPIC → Topic
  - Memory → HAS_ENTITY → Entity (各種関心事エンティティ)
- **スコアリング**:
  - エンティティの重要度でスコアリング
  - タイムスタンプの降順でスコアリング

## デザインパターン

### Agent: LangGraph パターン
- **StateGraph**: 状態遷移グラフで会話フローを管理
- **ツール**: LangChainのツールとして外部機能（検索等）を統合
- **ストリーミング**: `stream()` メソッドでリアルタイム応答
- **メモリ**: `DynamoDBChatMessageHistory` で会話履歴を管理

### Memory: バッチ処理パターン
- **チャンキング**: 会話履歴をhuman-aiペア単位で分割
- **並列保存**: OpenSearchとNeptuneに並列保存
- **エンティティ抽出**: Bedrockを使用してLLMベースで自動抽出
- **エラーハンドリング**: try-finally でリソースクローズを保証

### CDK: Construct パターン
- **Construct分離**: 機能ごとにConstructを分離
  - Network (VPC, Endpoints)
  - Agent (ECS)
  - Short Memory (DynamoDB, SQS)
  - Long Memory (OpenSearch, Neptune, Bastion)
  - Frontend (CloudFront, Lambda)
- **環境変数検証**: `config/validate-env.ts` で一元管理
- **Type-safe Config**: Zodでバリデーション

### レイヤードアーキテクチャ
```
┌──────────────────┐
│  Presentation    │ (FastAPI routes, Pydantic models)
├──────────────────┤
│  Application     │ (agent.py - LangGraph)
├──────────────────┤
│  Domain          │ (domains/ - ビジネスロジック)
├──────────────────┤
│  Infrastructure  │ (AWS SDK, LangChain integrations)
└──────────────────┘
```

**Agent構造**:
- `main.py`: Presentation層（FastAPI）
- `agent.py`: Application層（LangGraph グラフ定義）
- `domains/`: Domain層（ビジネスロジック）
  - `vector_retriever.py`: ベクトル検索
  - `neptune_graph.py`: グラフDB操作
  - `langchain_graph_retriever.py`: グラフ検索

**Memory構造**:
- `main.py`: Application層（SQS処理）
- `domains/`: Domain層（ビジネスロジック）
  - `chunking.py`: チャンキング
  - `vector_store.py`: ベクトル保存
  - `conversation_memory_manager.py`: メモリ管理
  - `neptune_kg_memory.py`: グラフ保存
- `utils/`: ユーティリティ

## RAG（Retrieval-Augmented Generation）パターン

### ハイブリッドRAG
このプロジェクトでは、以下の2つのRAGアプローチを組み合わせています：

1. **ベクトルRAG（OpenSearch）**:
   - ユーザークエリに意味的に類似する過去の会話を検索
   - コサイン類似度でランキング
   - Top-K（デフォルト3件）を取得

2. **グラフRAG（Neptune）**:
   - ユーザークエリからエンティティを抽出
   - グラフDB内の関連エンティティを検索
   - スコアリングで重要度を判定
   - 関連する会話を取得

3. **統合**:
   - ベクトルRAGとグラフRAGの結果を統合
   - LLMのコンテキストとして提供
   - より関連性の高い応答を生成

## インフラパターン（CDK）

### VPC設計
- **プライベートサブネット**: ECS, OpenSearch, Neptune
- **VPCエンドポイント**: Bedrock, DynamoDB, SQS等へのプライベート接続
- **セキュリティグループ**: 最小権限の原則

### ECS設計
- **Fargate**: サーバーレスコンテナ実行
- **タスク定義**: 環境変数でAWSリソース情報を渡す
- **Auto Scaling**: 負荷に応じて自動スケール（設定次第）

### CloudFront + Lambda@Edge
- **Edge Function**: リクエスト/レスポンス処理
- **キャッシング**: 静的アセットのキャッシュ
- **セキュリティ**: HTTPS強制

## セキュリティパターン

### 認証・認可
- **IAMロール**: ECSタスクロールで権限管理
- **最小権限**: 必要最小限の権限のみを付与

### ネットワークセキュリティ
- **プライベートサブネット**: DBは外部からアクセス不可
- **セキュリティグループ**: ポート単位でアクセス制御
- **VPCエンドポイント**: インターネット経由せずAWSサービスに接続

### データセキュリティ
- **環境変数**: 機密情報は環境変数で管理
- **暗号化**: DynamoDB, OpenSearch, Neptune で暗号化有効
- **.env除外**: `.gitignore` で `.env` を除外

## スケーラビリティパターン

### 水平スケーリング
- **ECS Auto Scaling**: CPU/メモリ使用率でスケール
- **DynamoDB**: オンデマンド or プロビジョニングキャパシティ
- **OpenSearch**: マルチノードクラスター

### 非同期処理
- **SQS**: 会話完了後の長期記憶保存を非同期化
- **バッチ処理**: Memoryサービスでバッチ処理

## モニタリングパターン

### ロギング
- **CloudWatch Logs**: ECSタスクのログを自動収集
- **Pythonログ**: `print()` でログ出力（将来的にはstructured loggingへ）

### メトリクス
- **CloudWatch Metrics**: ECS, DynamoDB, OpenSearch, Neptuneのメトリクスを監視
- **カスタムメトリクス**: 必要に応じてカスタムメトリクスを追加

## コスト最適化パターン

### リソース最適化
- **Fargate Spot**: 本番環境以外でSpotインスタンスを使用（設定次第）
- **DynamoDB On-Demand**: トラフィックが不定期な場合はオンデマンド
- **OpenSearch最適インスタンス**: ワークロードに応じたインスタンスタイプ選択

### 開発環境
- **条件付きリソース**: 開発環境では最小構成
- **タイムアウト**: 不要なリソースの自動停止（設定次第）
