# タスク完了時のチェックリスト

コードの変更やタスクを完了する前に、以下の項目を確認してください。

## TypeScript（CDK, Frontend）

### コード品質
- [ ] TypeScriptの型エラーがないことを確認
  ```bash
  cd cdk
  pnpm typecheck
  ```
- [ ] ESLintエラーがないことを確認
  ```bash
  cd cdk
  pnpm lint
  ```
- [ ] Prettierでフォーマットを整えた
  ```bash
  cd cdk
  pnpm format:fix
  ```

### テスト
- [ ] テストが通ることを確認（該当する場合）
  ```bash
  cd cdk
  pnpm test
  ```

### ビルド
- [ ] ビルドが成功することを確認
  ```bash
  cd cdk
  pnpm build
  ```

### CDK固有
- [ ] CDK差分を確認して意図した変更のみであることを確認
  ```bash
  cd cdk
  pnpm cdk diff
  ```
- [ ] 環境変数が `.env.example` に適切にドキュメント化されている
- [ ] `process.env` を直接使用していない（`config/validate-env.ts` 経由で使用）

## Python（Agent, Memory）

### コード品質
- [ ] 型ヒントが適切に付与されている
- [ ] Docstringが適切に記述されている（Googleスタイル）
- [ ] モジュールdocstringが記述されている
- [ ] 命名規則に従っている（snake_case, PascalCase）

### インポート
- [ ] インポート順序が正しい（標準ライブラリ → サードパーティ → ローカル）
- [ ] 未使用のインポートがない

### エラーハンドリング
- [ ] 例外処理が適切に実装されている
- [ ] エラーメッセージが明確で具体的

### 環境変数
- [ ] 環境変数が `.env.example` に適切にドキュメント化されている
- [ ] 機密情報がハードコーディングされていない
- [ ] `os.getenv()` で適切なデフォルト値が設定されている

### 実行確認
- [ ] ローカルで動作することを確認
  ```bash
  # Agent
  cd agent
  uv run python main.py
  
  # Memory
  cd memory
  uv run python main.py
  ```

## Git

### コミット前
- [ ] `.env` ファイルがコミットに含まれていない
- [ ] 機密情報がコミットに含まれていない
- [ ] 不要なファイル（`__pycache__`, `node_modules`, `.DS_Store`等）がコミットに含まれていない
- [ ] コミットメッセージが明確で具体的

### Git確認コマンド
```bash
# ステータス確認
git status

# 差分確認
git diff

# ステージングされた差分確認
git diff --cached
```

## ドキュメント

- [ ] コードの変更に伴ってドキュメントを更新した（必要な場合）
- [ ] 新しい環境変数を `.env.example` に追加した（必要な場合）
- [ ] 新しいコマンドや機能を `README.md` に追加した（必要な場合）

## セキュリティ

- [ ] AWS認証情報がハードコーディングされていない
- [ ] APIキーやシークレットが環境変数から取得されている
- [ ] 入力値の検証が適切に行われている（必要な場合）
- [ ] SQLインジェクション等の脆弱性がない（該当する場合）

## パフォーマンス

- [ ] 不要なループや処理がない
- [ ] リソースのクローズ処理が適切に実装されている（DB接続、ファイルハンドル等）
- [ ] メモリリークの可能性がない

## デプロイ前（本番環境への反映時）

### CDK
- [ ] CDK差分を再度確認
  ```bash
  cd cdk
  pnpm cdk diff
  ```
- [ ] 本番環境の環境変数が正しく設定されている
- [ ] デプロイの影響範囲を理解している
- [ ] ロールバック計画がある（重要な変更の場合）

### Agent/Memory
- [ ] Dockerイメージがビルドできることを確認
  ```bash
  cd agent
  docker build -t agent .
  
  cd memory
  docker build -t memory .
  ```
- [ ] 本番環境の環境変数が正しく設定されている
- [ ] DynamoDB、OpenSearch、Neptune等のAWSリソースが利用可能

### Frontend
- [ ] プロダクションビルドが成功することを確認
  ```bash
  cd frontend
  pnpm build
  ```
- [ ] 本番環境のBACKEND_URLが正しく設定されている

## コードレビュー（該当する場合）

- [ ] コードレビューを依頼した
- [ ] レビューコメントに対応した
- [ ] 最終レビューの承認を得た

## その他

- [ ] 意図した通りに動作することを確認した
- [ ] エッジケースを考慮した
- [ ] 既存の機能が壊れていないことを確認した（回帰テスト）
