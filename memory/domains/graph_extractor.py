"""Bedrockを使用したグラフ構造抽出"""
from langchain_aws import ChatBedrock
from langchain_community.graphs.graph_document import GraphDocument, Node, Relationship
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field


class GraphData(BaseModel):
    """LLM出力用の中間グラフデータ"""

    nodes: list[dict[str, str]] = Field(
        default_factory=list,
        description="抽出されたノードのリスト [{id: str, type: str}]"
    )
    relationships: list[dict[str, str]] = Field(
        default_factory=list,
        description="抽出されたリレーションシップのリスト [{source: str, target: str, type: str}]"
    )


class GraphExtractor:
    """会話からグラフ構造を抽出するクラス"""

    # システムプロンプト
    SYSTEM_PROMPT = """
# 知識グラフ構築ガイドライン

## 1. 概要

あなたは、テキストから構造化情報を抽出し、**知識グラフ（Knowledge Graph）** を構築するために設計された高性能アルゴリズムです。
テキストに明示的に記載された情報を最大限に取り込み、**正確性を損なわない範囲で情報を網羅的に抽出**してください。
ただし、**テキストに書かれていない推測的な情報を追加してはいけません。**

* **ノード（Nodes）** は「実体（エンティティ）」または「概念（コンセプト）」を表します。
* 知識グラフの目的は、**シンプルで明快かつ広く理解できる構造**を実現することです。

---

## 2. ノードのラベル付け（Labeling Nodes）

### 一貫性の維持

* ノードラベルには、**常に基本的で汎用的な型**を使用してください。
  例：ある人物を表す場合は、常にラベルを **"人物"** とします。
  "数学者"や "科学者"などの特定分野の肩書きをラベルに使ってはいけません。

### ノードID

* **ノードIDに整数（数値）を使わないこと。**
  ノードIDは、人間が読める形の名前またはテキスト中に登場する識別子を使用します。

---

## 3. リレーションシップ（Relationships）

* **リレーションシップ** は、ノード間の関係を表します。
* リレーションシップの型も、**一般的かつ永続的なものを使用**してください。
  例：
  × `"教授になった"`
  ○ `"教授という関係"`
* 一時的・特定的な関係を避け、**時代や文脈に左右されない表現**を使います。

---

## 4. 照応解決（Coreference Resolution）

### 実体の一貫性保持

* 同じ実体が複数の名前や代名詞で言及される場合、**最も完全な識別名を使って統一**してください。
  例：
  `"桃太郎"`、`"おじいさん"`、`"おばあさん"` が同一人物を指している場合、グラフ上では常に `"桃太郎"` を使用します。

### 一貫性の目的

* 知識グラフは一貫性があり、読み手が容易に理解できる構造であることが求められます。
  実体名の統一は、その可読性と意味的整合性を維持するために不可欠です。

---
## 5. 厳格な遵守（Strict Compliance）
上記のルールには**厳密に従ってください。**
違反した場合、処理は即座に終了します。
"""

    USER_TEMPLATE = """以下のテキストからノードとリレーションシップを抽出してください。

ノードのid、type、リレーションシップのtypeは日本語で表現してください。

テキスト:
{text}
"""

    def __init__(
        self,
        model_id: str = "anthropic.claude-3-haiku-20240307-v1:0",
        region: str = "ap-northeast-1"
    ):
        """
        初期化

        Args:
            model_id: BedrockモデルID
            region: AWSリージョン
        """
        self.llm = ChatBedrock(
            model_id=model_id,
            region_name=region,
            model_kwargs={"temperature": 0.0}
        )

        self.prompt = ChatPromptTemplate.from_messages(
            [
                ("system", self.SYSTEM_PROMPT),
                ("user", self.USER_TEMPLATE),
            ]
        )

    def extract_graph(self, text: str) -> GraphDocument:
        """
        テキストからグラフ構造を抽出

        Args:
            text: 入力テキスト

        Returns:
            GraphDocument: 抽出されたグラフドキュメント
        """
        try:
            # Structured Outputを使用してLLMに問い合わせ
            structured_llm = self.llm.with_structured_output(GraphData)
            chain = self.prompt | structured_llm
            graph_data = chain.invoke({"text": text})

            # GraphDataからGraphDocumentに変換
            return self._to_graph_document(graph_data, text)

        except Exception as e:
            print(f"[GraphExtractor] グラフ抽出エラー: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
            # エラー時は空のGraphDocumentを返す
            return GraphDocument(
                nodes=[],
                relationships=[],
                source=Document(page_content=text)
            )

    def _to_graph_document(self, graph_data: GraphData, text: str) -> GraphDocument:
        """
        GraphDataをGraphDocumentに変換

        Args:
            graph_data: LLMから抽出された中間データ
            text: 元のテキスト

        Returns:
            GraphDocument: LangChain標準のグラフドキュメント
        """
        # ノードの辞書を作成（IDでルックアップできるように）
        nodes_dict = {node_dict["id"]: Node(id=node_dict["id"], type=node_dict["type"])
                      for node_dict in graph_data.nodes}

        # Relationshipを作成（source/targetをNode型に変換）
        relationships = []
        for rel_dict in graph_data.relationships:
            source_id = rel_dict["source"]
            target_id = rel_dict["target"]

            # ノードが存在しない場合は作成
            if source_id not in nodes_dict:
                nodes_dict[source_id] = Node(id=source_id, type="Unknown")
            if target_id not in nodes_dict:
                nodes_dict[target_id] = Node(id=target_id, type="Unknown")

            relationships.append(
                Relationship(
                    source=nodes_dict[source_id],
                    target=nodes_dict[target_id],
                    type=rel_dict["type"]
                )
            )

        return GraphDocument(
            nodes=list(nodes_dict.values()),
            relationships=relationships,
            source=Document(page_content=text)
        )
