# コーディングスタイルと規約

## TypeScript（CDK, Frontend）

### 一般規約
- **strictモード有効**: すべてのTypeScriptプロジェクトで有効
- **クォート**: ダブルクォート `"`
- **セミコロン**: 必須
- **インデント**: 2スペース

### ESLint設定（CDK）
- `@eslint/js` - JavaScript推奨ルール
- `typescript-eslint` - TypeScript推奨ルール
- `eslint-plugin-awscdk` - CDK推奨ルール
- `eslint-plugin-n` - Node.js推奨ルール
- `eslint-config-prettier` - Prettierとの統合

### カスタムルール（CDK）
```javascript
{
  "quotes": ["error", "double"],
  "semi": ["error", "always"],
  "n/no-process-env": "error", // process.envの直接アクセスを禁止
  "@typescript-eslint/consistent-type-imports": [
    "warn",
    { "prefer": "type-imports", "fixStyle": "separate-type-imports" }
  ]
}
```

**例外**: `config/validate-env.ts` では `process.env` の使用を許可

### Prettier設定（CDK）
```javascript
{
  endOfLine: "lf",
  printWidth: 80,
  tabWidth: 2,
  semi: true,
  singleQuote: false,
  trailingComma: "es5",
  bracketSpacing: true,
  htmlWhitespaceSensitivity: "css"
}
```

### インポート順序（CDK）
Prettierプラグイン `@ianvs/prettier-plugin-sort-imports` を使用:
1. 型インポート
2. `aws-cdk-lib`
3. `constructs`
4. サードパーティモジュール
5. 型インポート（相対パス）
6. `@/` エイリアス
7. `../` 相対パス
8. `./` 相対パス

### TypeScript設定
- **target**: ES2022 (CDK), ES2017 (Frontend)
- **module**: NodeNext (CDK), esnext (Frontend)
- **strict**: true
- **noImplicitAny**: true
- **strictNullChecks**: true
- **skipLibCheck**: true
- **パスエイリアス**: `@/*` を使用

### 命名規則
- **ファイル名**: kebab-case（例: `agent-ecs.ts`, `vpc-endpoint.ts`）
- **クラス名**: PascalCase（例: `MainStack`, `VectorRetriever`）
- **関数名**: camelCase（例: `createVpc`, `validateEnv`）
- **定数**: UPPER_SNAKE_CASE（例: `AWS_REGION`）
- **インターフェース**: PascalCase + `Props`サフィックス（例: `MainStackProps`）

## Python（Agent, Memory）

### 一般規約
- **Pythonバージョン**: 3.13+
- **パッケージマネージャー**: uv
- **インデント**: 4スペース
- **クォート**: ダブルクォート `"`（ただし一部でシングルクォートも使用）
- **型ヒント**: 必須（Python 3.10+ union syntax使用: `str | None`）

### Docstring規約
Googleスタイルを使用:
```python
def function_name(param1: str, param2: int) -> bool:
    """
    関数の説明（1行目）

    Args:
        param1: パラメータ1の説明
        param2: パラメータ2の説明

    Returns:
        戻り値の説明
    """
```

### モジュールDocstring
各ファイルの先頭にモジュールdocstringを記述:
```python
"""モジュールの説明"""
```

### 命名規則
- **ファイル名**: snake_case（例: `vector_retriever.py`, `chunking.py`）
- **クラス名**: PascalCase（例: `VectorRetriever`, `ConversationVectorStore`）
- **関数名**: snake_case（例: `search_relevant_memories`, `chunking`）
- **変数名**: snake_case（例: `user_id`, `session_id`）
- **定数**: UPPER_SNAKE_CASE（例: `DEFAULT_REGION`）
- **プライベートメンバー**: `_` プレフィックス（例: `_internal_method`）

### インポート順序
1. 標準ライブラリ
2. サードパーティライブラリ
3. ローカルモジュール

例:
```python
"""モジュールdocstring"""
import os
from typing import Any

from langchain_community.vectorstores import OpenSearchVectorSearch
from langchain_aws import BedrockEmbeddings

from domains.chunking import chunking
```

### 型ヒントの使用
- すべての関数パラメータに型ヒントを付ける
- 戻り値にも型ヒントを付ける
- Python 3.10+ union syntax を使用: `str | None`（`Optional[str]` は使わない）
- `typing.Any`, `typing.Dict`, `typing.List` などを適切に使用

### エラーハンドリング
- 例外を適切にキャッチして処理
- ログ出力には `print()` を使用（現在はロガー未使用）
- エラーメッセージは明確で具体的に

### 環境変数の取得
- `os.getenv()` を使用
- デフォルト値を適切に設定
- `.env.example` に必要な環境変数をドキュメント化

### クラス設計
- 1クラス1責務の原則
- `__init__` メソッドで初期化を完了
- 必要に応じてクローズメソッド（`close()`, `__enter__`, `__exit__`）を実装

## 共通規約

### Git
- `.gitignore` で以下を除外:
  - `node_modules`, `.venv`
  - `.env`
  - `.DS_Store`
  - ビルド成果物（`build/`, `dist/`, `cdk.out/`, `.next/`）
  - Python生成ファイル（`__pycache__/`, `*.pyc`）
  - TypeScript生成ファイル（`*.d.ts`）

### ドキュメント
- 各ディレクトリに `README.md` を配置（任意）
- `.env.example` で必要な環境変数をドキュメント化（必須）

### セキュリティ
- 環境変数から機密情報を取得（ハードコーディング禁止）
- `.env` ファイルはgitにコミットしない
- AWS認証情報は環境変数またはIAMロールで管理
