# 推奨コマンド

## CDK（インフラ構築）

### セットアップ
```bash
cd cdk
pnpm install
```

### 開発コマンド
```bash
# TypeScriptビルド
pnpm build

# TypeScriptビルド（監視モード）
pnpm watch

# 型チェック
pnpm typecheck

# リント
pnpm lint

# リント（自動修正）
pnpm lint:fix

# フォーマット
pnpm format

# フォーマット（自動修正）
pnpm format:fix

# テスト
pnpm test

# node_modulesクリーン
pnpm clean
```

### CDKコマンド
```bash
# CDK差分確認
pnpm cdk diff

# CDKデプロイ
pnpm cdk deploy

# CDK合成
pnpm cdk synth

# CDKスタック一覧
pnpm cdk list
```

## Agent（対話応答サーバー）

### セットアップ
```bash
cd agent

# uvでPython環境構築
uv sync

# または仮想環境作成
uv venv
source .venv/bin/activate  # macOS/Linux
# .venv\Scripts\activate   # Windows

# 依存関係インストール
uv pip install -e .
```

### 開発コマンド
```bash
# .envファイルを作成
cp .env.example .env
# .envファイルを編集して環境変数を設定

# ローカル起動（port 8080）
uv run python main.py

# または仮想環境から起動
source .venv/bin/activate
python main.py
```

### Dockerコマンド
```bash
# Dockerイメージビルド
docker build -t agent .

# Dockerコンテナ起動
docker run -p 8080:8080 --env-file .env agent
```

## Memory（長期記憶保存バッチ）

### セットアップ
```bash
cd memory

# uvでPython環境構築
uv sync

# または仮想環境作成
uv venv
source .venv/bin/activate  # macOS/Linux

# 依存関係インストール
uv pip install -e .
```

### 開発コマンド
```bash
# .envファイルを作成
cp .env.example .env
# .envファイルを編集して環境変数を設定

# SQSメッセージ処理（main.pyはSQS受信用）
# 実際の起動はCDKでデプロイされたECSタスク経由
```

### Dockerコマンド
```bash
# Dockerイメージビルド
docker build -t memory .

# Dockerコンテナ起動
docker run --env-file .env memory
```

## Frontend

### セットアップ
```bash
cd frontend
pnpm install
```

### 開発コマンド
```bash
# 開発サーバー起動（Turbopack）
pnpm dev

# プロダクションビルド
pnpm build

# プロダクションサーバー起動
pnpm start
```

### Dockerコマンド
```bash
# Dockerイメージビルド
docker build -t frontend .

# Dockerコンテナ起動
docker run -p 3000:3000 frontend
```

## 全体開発フロー

### 1. 環境変数設定
各ディレクトリで `.env.example` を `.env` にコピーして編集:
```bash
# CDK
cp cdk/.env.example cdk/.env

# Agent
cp agent/.env.example agent/.env

# Memory
cp memory/.env.example memory/.env

# Frontend
cp frontend/.env.example frontend/.env
```

### 2. インフラデプロイ
```bash
cd cdk
pnpm install
pnpm build
pnpm cdk deploy
```

### 3. ローカル開発
```bash
# Agent起動（ターミナル1）
cd agent
uv run python main.py

# Frontend起動（ターミナル2）
cd frontend
pnpm dev
```

## macOS特有のコマンド

### Homebrewでツールインストール
```bash
# uvインストール
brew install uv

# Node.jsインストール（pnpm用）
brew install node

# pnpmインストール
npm install -g pnpm

# AWS CLIインストール
brew install awscli
```

### ファイル検索・操作
```bash
# ファイル検索（BSD find）
find . -name "*.py"

# テキスト検索（BSD grep）
grep -r "search_term" .

# ディレクトリ一覧
ls -la

# ファイル内容表示
cat file.txt

# プロセス確認
ps aux | grep python
```

## 便利なGitコマンド

```bash
# ステータス確認
git status

# 変更差分確認
git diff

# ステージング
git add .

# コミット
git commit -m "commit message"

# プッシュ
git push

# ブランチ作成・切り替え
git checkout -b feature/new-feature

# ブランチ一覧
git branch
```
