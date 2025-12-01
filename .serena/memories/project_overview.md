# プロジェクト概要

## プロジェクトの目的
生成AIとの会話履歴を短期記憶・長期記憶として保存・利用するシステム。

### 主な機能
- 生成AIとの会話履歴を短期記憶として保存
- 短期記憶を処理して長期記憶として保存
  - OpenSearch: ベクトル検索用
  - Neptune: グラフデータベース（エンティティ抽出・関係性保存）
- 短期記憶・長期記憶を応答生成に利用

## 技術スタック

### Agent（対話応答サーバー）
- Python 3.13+
- FastAPI + uvicorn (port 8080)
- LangChain, LangGraph
- AWS Bedrock (LLM)
- DynamoDB (短期記憶)
- OpenSearch (長期記憶 - ベクトル検索)
- Neptune (長期記憶 - グラフDB)
- パッケージマネージャー: uv

### Memory（長期記憶保存バッチ）
- Python 3.13+
- LangChain, LangGraph
- AWS Bedrock (エンティティ抽出)
- OpenSearch (ベクトル検索)
- Neptune (グラフDB)
- SQSメッセージ処理
- パッケージマネージャー: uv

### Frontend
- Next.js 15.5 (Turbopack)
- React 19
- TypeScript 5
- TailwindCSS 4
- AWS SDK (Bedrock, Lambda)
- パッケージマネージャー: pnpm

### CDK（インフラ構築）
- AWS CDK 2.215
- TypeScript 5.6
- Jest（テスト）
- ESLint + Prettier（リント・フォーマット）
- パッケージマネージャー: pnpm

## プロジェクト構造

```
study-ai-memory/
├── agent/              # 対話応答用のFastAPIサーバー
│   ├── agent.py       # メインのグラフ処理
│   ├── main.py        # FastAPIエントリーポイント
│   ├── domains/       # ドメインロジック
│   │   ├── vector_retriever.py        # ベクトル検索
│   │   ├── neptune_graph.py           # Neptuneグラフ操作
│   │   └── langchain_graph_retriever.py
│   └── pyproject.toml
│
├── memory/            # 長期記憶保存用バッチ処理
│   ├── main.py        # SQSメッセージ処理エントリーポイント
│   ├── domains/       # ドメインロジック
│   │   ├── chunking.py                # 会話のチャンキング
│   │   ├── vector_store.py            # OpenSearchベクトル保存
│   │   ├── neptune_graph.py           # Neptuneグラフ操作
│   │   ├── conversation_memory_manager.py
│   │   └── neptune_kg_memory.py
│   ├── utils/         # ユーティリティ
│   └── pyproject.toml
│
├── frontend/          # Next.jsフロントエンド
│   ├── app/           # Next.js App Router
│   ├── package.json
│   └── tsconfig.json
│
├── cdk/               # AWSインフラ構築
│   ├── bin/           # CDKエントリーポイント
│   ├── lib/           # CDKスタック
│   │   ├── main-stack.ts
│   │   ├── edge-function-stack.ts
│   │   └── constructs/
│   │       ├── agent/          # Agentインフラ
│   │       ├── short-memory/   # 短期記憶（DynamoDB, SQS）
│   │       ├── long-memory/    # 長期記憶（OpenSearch, Neptune）
│   │       ├── frontend/       # フロントエンド（CloudFront, Lambda）
│   │       └── network/        # VPC, エンドポイント
│   ├── config/        # 環境設定
│   └── package.json
│
└── README.md
```

## 記憶管理の仕組み

### 管理ID
- **UserID**: ユーザーを管理するID（同一の自分を判断）
- **SessionID**: 短期記憶を管理するID（一連の会話を判断）
- **MemoryID**: 長期記憶を管理するID

### 短期記憶（DynamoDB）
- ユーザー名とセッションIDで記憶を管理
- 同じセッションIDの記憶を取得
- ブラウザリロードの度にフロントでランダム生成（簡易実装）

### 長期記憶
#### OpenSearch（ベクトル検索）
- 会話をベクトル化して保存
- ユーザークエリに関連する過去の会話を検索

#### Neptune（グラフDB）
- Bedrockを使って会話からエンティティを抽出
- 抽出するエンティティタイプ:
  - 概要: topics
  - 関心事: persons, locations, activities, emotions, traits, items, hobbies
- エンティティ間の関係性をグラフとして保存
- スコアリング機能:
  - エンティティの重要度ごとにスコアリング
  - タイムスタンプの降順でスコアリング

## 環境変数
各ディレクトリに `.env.example` が配置されている。必要に応じてコピーして `.env` を作成。

### agent/.env
- AWS認証情報
- DynamoDB設定
- Bedrock設定
- OpenSearch設定
- Neptune設定

### memory/.env
- AWS認証情報
- Bedrock設定
- OpenSearch設定
- Neptune設定

### frontend/.env
- BACKEND_URL

### cdk/.env
- ACCOUNT_ID
