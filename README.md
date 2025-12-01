# やったこと
- 生成AIとの会話履歴を短期記憶として保存する。
- 短期記憶を処理して、長期記憶として保存する。
  - Opensearch
  - Neputune
- 短期記憶、長期記憶を応答に利用する

*注意*  
- ローカルでは動きません！
- 9割生成AIで製造しています！


![アーキテクチャ](アーキテクチャ.jpg)

# 構成
- cdk/
  - AWSインフラの構築
    - アーキテクチャ.drawio 参照
- frontend/
  - Next.jsのフロントエンド
- agent/
  - 対話応答用のエージェント
- memory/
  - 長期記憶保存用のバッヂ処理

# 記憶関連でやったこと

## 管理ID
- UserId
  - ユーザーを管理するID
    - IDが同じであるならば、同一の自分と判断出来る。
- SessionID
  - 短期記憶を管理するID
    - IDが同じであるならば、一連の会話だと判断出来る。
- MemoryID
  - 長期記憶を管理するID
    - IDが同じであるならば、同じOpensearchやNeptune間で長期記憶だと判断出来る。

## 記憶保存の実装
- 短期記憶の保存
  - agent/agent.pyに実装
    - DynamoDBChatMessageHistory
- 長期記憶のベクトル保存
  - memory/domains/vector_store.py
    - OpenSearchVectorSearch
- 長期記憶のグラフ保存
  - LLMGraphTransformerの解説を参考に生成AIが実装
    - https://zenn.dev/timelab/articles/2fd957374ed8da

## 短期記憶
- ユーザー名とセッションIDで記憶を管理
  - 今回は簡単に、ブラウザリロードの度にフロントでランダム生成

## 長期記憶
### Opensearchへの保存処理
OpenSearchVectorSearchでベクトル化して保存

### Neptuneへの保存処理
Bedrockを使って、会話からエンティティを抽出。
今回抽出する会話エンティティは下記種類になるよう指示。
- persons
- locations
- activities
- emotions
- traits
- items
- hobbies

処理結果を保存します。
- ユーザー情報
- Session情報
- Memory情報
  - MemoryID
  - 会話の情報
- 会話から抽出した概要のエンティティ
  - topics
- 会話から抽出した関心事のエンティティ
  - persons
  - locations
  - activities
  - emotions
  - traits
  - items
  - hobbies

## 記憶取得
### 短期記憶
- 同じセッションIDの記憶が取得する

### 長期記憶
#### Opensearch（ベクトル）
- ベクトル検索する
  - langchain_communityはすごい。

#### Neptune（グラフ）
- 会話からエンティティを抽出
- エンティティ毎に検索

# 対話
## 記憶登録文章
今日、田中さんと山田さんがオフィスで新しい新時代創生プロジェクトについて話していました。
田中さんはマーケティング部で働いています。
山田さんは開発チームのリーダーです。
田中さんと山田さんは大学時代の同級生です。
プロジェクトは来月から始まる予定です。

## 記憶取得文章
田中と山田について教えて下さい。関係性やステータスについて。
プロジェクトについて教えて下さい。担当者やそれぞれの立場について。