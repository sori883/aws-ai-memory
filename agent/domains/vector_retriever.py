"""ベクトルストアから長期記憶を取得するRAGモジュール"""
import os
from langchain_community.vectorstores import OpenSearchVectorSearch
from langchain_aws import BedrockEmbeddings


class VectorRetriever:
    """ベクトルストア（OpenSearch）から関連する過去の会話を取得"""

    def __init__(
        self,
        opensearch_url: str | None = None,
        index_name: str | None = None,
        region_name: str | None = None
    ):
        """
        初期化

        Args:
            opensearch_url: OpenSearchのURL（環境変数から取得可能）
            index_name: インデックス名（環境変数から取得可能）
            region_name: AWSリージョン（環境変数から取得可能）
        """
        # 環境変数から接続情報を取得
        host = opensearch_url or os.getenv("OPENSEARCH_HOST")
        if host and not host.startswith("https://"):
            host = f"https://{host}:443"

        region = region_name or os.getenv("AWS_DEFAULT_REGION", "ap-northeast-1")
        index = index_name or os.getenv("OPENSEARCH_INDEX_NAME", "conversation-memory")
        model_id = os.getenv("BEDROCK_EMBEDDING_MODEL_ID", "amazon.titan-embed-text-v2:0")

        # Embeddings初期化
        self.embeddings = BedrockEmbeddings(
            model_id=model_id,
            region_name=region
        )

        # OpenSearch VectorStore初期化
        self.vector_store = OpenSearchVectorSearch(
            opensearch_url=host,
            index_name=index,
            embedding_function=self.embeddings,
            engine="nmslib",
            space_type="cosinesimil",
            ef_construction=512,
            m=16
        )

    def search_relevant_memories(
        self,
        query: str,
        user_id: str,
        k: int = 3
    ) -> list[tuple[str, float]]:
        """
        ユーザーの質問に関連する過去の会話を検索

        Args:
            query: ユーザーの質問
            user_id: ユーザーID（フィルタリング用）
            k: 取得する会話数（デフォルト3件）

        Returns:
            (会話テキスト, スコア)のタプルリスト（スコアは0～1の範囲）
        """
        try:
            # user_idでフィルタリングして類似検索
            # OpenSearchVectorSearchのsimilarity_search_with_scoreを使用
            results = self.vector_store.similarity_search_with_score(
                query=query,
                k=k,
                search_kwargs={
                    "filter": {"term": {"metadata.user_id": user_id}}
                }
            )

            # スコアとテキストを抽出
            memories = []
            for doc, score in results:
                memories.append((doc.page_content, score))
                print(f"[VectorRetriever] Found memory (score: {score:.4f}): {doc.page_content[:100]}...")

            return memories

        except Exception as e:
            error_msg = str(e)
            if "index_not_found_exception" in error_msg:
                print(f"[VectorRetriever] Index not found - no memories stored yet")
            else:
                print(f"[VectorRetriever] Error searching memories: {e}")
            return []

    def format_memories_for_prompt(self, memories: list[str]) -> str:
        """
        取得した記憶をプロンプト用にフォーマット

        Args:
            memories: 過去の会話リスト

        Returns:
            プロンプトに挿入する文字列
        """
        if not memories:
            return ""

        formatted = "\n\n以下は過去の関連する会話履歴です:\n"
        for i, memory in enumerate(memories, 1):
            formatted += f"\n[過去の会話 {i}]\n{memory}\n"

        return formatted
