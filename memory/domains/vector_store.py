"""OpenSearchベクトルストア（Langchain使用）"""
import os
from langchain_community.vectorstores import OpenSearchVectorSearch
from langchain_aws import BedrockEmbeddings


class ConversationVectorStore:
    """Langchainを使ったOpenSearchベクトルストア"""

    def __init__(
        self,
        opensearch_url: str | None = None,
        index_name: str | None = None,
        region_name: str | None = None
    ):
        """
        初期化

        Args:
            opensearch_url: OpenSearchのURL（.envから取得可能）
            index_name: インデックス名（.envから取得可能）
            region_name: AWSリージョン（.envから取得可能）
        """
        # .envから接続情報を取得
        host = opensearch_url or os.getenv("OPENSEARCH_HOST")
        if not host.startswith("https://"):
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

    def save_memory(
        self,
        memory_id: str,
        user_id: str,
        session_id: str,
        combined_text: str,
        last_updated_at: str | None = None
    ) -> None:
        """
        メモリを保存（自動的にベクトル化される）

        Args:
            memory_id: メモリID (user_id_session_id)
            user_id: ユーザーID
            session_id: セッションID
            combined_text: 結合テキスト
            last_updated_at: 最終更新時刻（オプション）
        """
        metadata = {
            'memory_id': memory_id,
            'user_id': user_id,
            'session_id': session_id
        }

        if last_updated_at:
            metadata['last_updated_at'] = last_updated_at

        # テキストを渡すだけで自動的にベクトル化して保存
        self.vector_store.add_texts(
            texts=[combined_text],
            metadatas=[metadata]
        )

        print(f"Saved memory: {memory_id}")

 