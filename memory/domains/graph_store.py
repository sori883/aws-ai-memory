"""会話グラフストア（独自GraphExtractor版）"""
import uuid
from typing import Any

from .graph_extractor import GraphExtractor
from .neptune_graph import NeptuneGraph


class ConversationGraphStore:
    """
    会話グラフストアクラス

    独自のGraphExtractorを使用して、
    会話からエンティティと関係性をBedrockで自動抽出し、
    Neptuneグラフに保存します。
    """

    def __init__(
        self,
        user_id: str,
        session_id: str,
        neptune_endpoint: str | None = None,
        model_id: str = "anthropic.claude-3-haiku-20240307-v1:0",
        region: str = "ap-northeast-1"
    ):
        """
        初期化

        Args:
            user_id: ユーザーID
            session_id: セッションID
            neptune_endpoint: NeptuneエンドポイントURL
            model_id: BedrockモデルID
            region: AWSリージョン
        """
        self.user_id = user_id
        self.session_id = session_id

        # GraphExtractor初期化
        print(f"[ConversationGraphStore] GraphExtractor初期化中... (model: {model_id})")
        try:
            self.graph_extractor = GraphExtractor(
                model_id=model_id,
                region=region
            )
            print(f"[ConversationGraphStore] GraphExtractor初期化完了")
        except Exception as e:
            print(f"[ConversationGraphStore] GraphExtractor初期化エラー: {type(e).__name__}: {e}")
            raise

        # NeptuneGraph初期化
        print(f"[ConversationGraphStore] NeptuneGraph初期化中...")
        self.graph = NeptuneGraph(neptune_endpoint=neptune_endpoint)
        print(f"[ConversationGraphStore] NeptuneGraph初期化完了")

    def add_conversation(
        self,
        human_message: str,
        ai_message: str,
        memory_id: str | None = None,
        last_updated_at: str | None = None
    ) -> dict[str, Any]:
        """
        会話を追加し、エンティティと関係性を抽出してグラフに保存

        Args:
            human_message: 人間の発言
            ai_message: AIの応答
            memory_id: メモリID（オプション、未指定の場合は自動生成）
            last_updated_at: タイムスタンプ（オプション）

        Returns:
            抽出結果の辞書
        """
        # メモリIDを生成または使用
        memory_id = memory_id or str(uuid.uuid4())

        # 会話テキストを作成
        conversation_text = f"Human: {human_message}\nAI: {ai_message}"
        print(f"[ConversationGraphStore] 会話テキスト: {conversation_text[:100]}...")
        print(f"[ConversationGraphStore] Memory ID: {memory_id}")

        # GraphExtractorでエンティティと関係性を抽出
        print(f"[ConversationGraphStore] エンティティ抽出中...")
        graph_doc = self.graph_extractor.extract_graph(conversation_text)
        print(f"[ConversationGraphStore] リレーション抽出完了: {graph_doc.nodes}")  
        print(f"[ConversationGraphStore] リレーション抽出完了: {graph_doc.relationships}")
        print(f"[ConversationGraphStore] エンティティ抽出完了: ノード{len(graph_doc.nodes)}件, リレーション{len(graph_doc.relationships)}件")

        # Memoryノードを作成（会話本文を保存）
        try:
            print(f"[ConversationGraphStore] Memoryノード作成中...")
            conversation_text = graph_doc.source.page_content
            self.graph.add_memory_node(
                memory_id=memory_id,
                conversation_text=conversation_text,
                user_id=self.user_id,
                session_id=self.session_id,
                timestamp=last_updated_at
            )
            print(f"[ConversationGraphStore] Memoryノード作成完了")
        except Exception as e:
            print(f"[ConversationGraphStore] Memoryノード作成エラー: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()

        # 抽出されたノードとリレーションをNeptuneに保存
        entities = []
        triplets = []

        # ノードを保存
        if graph_doc.nodes:
            try:
                print(f"[ConversationGraphStore] ノード保存中: {len(graph_doc.nodes)}件")
                self.graph.add_graph_nodes(
                    graph_doc.nodes,
                    user_id=self.user_id,
                    session_id=self.session_id,
                    memory_id=memory_id,
                    timestamp=last_updated_at
                )
                entities = [node.id for node in graph_doc.nodes]
                print(f"[ConversationGraphStore] ノード保存完了")
            except Exception as e:
                print(f"[ConversationGraphStore] ノード保存エラー: {type(e).__name__}: {e}")
                import traceback
                traceback.print_exc()

        # リレーションを保存
        if graph_doc.relationships:
            try:
                print(f"[ConversationGraphStore] リレーション保存中: {len(graph_doc.relationships)}件")
                self.graph.add_graph_relationships(graph_doc.relationships)
                triplets = [
                    (rel.source.id, rel.type, rel.target.id)  # Node型なので.idでIDを取得
                    for rel in graph_doc.relationships
                ]
                print(f"[ConversationGraphStore] リレーション保存完了")
            except Exception as e:
                print(f"[ConversationGraphStore] リレーション保存エラー: {type(e).__name__}: {e}")
                import traceback
                traceback.print_exc()

        # エンティティからMemoryノードへのリレーションを作成
        if graph_doc.nodes:
            try:
                print(f"[ConversationGraphStore] エンティティ->Memoryリレーション作成中: {len(graph_doc.nodes)}件")
                for node in graph_doc.nodes:
                    self.graph.add_entity_to_memory_relationship(
                        entity_id=node.id,
                        entity_type=node.type,
                        memory_id=memory_id
                    )
                print(f"[ConversationGraphStore] エンティティ->Memoryリレーション作成完了")
            except Exception as e:
                print(f"[ConversationGraphStore] エンティティ->Memoryリレーション作成エラー: {type(e).__name__}: {e}")
                import traceback
                traceback.print_exc()

        return {
            "memory_id": memory_id,
            "user_id": self.user_id,
            "session_id": self.session_id,
            "entities": entities,
            "triplets": triplets,
            "human_message": human_message,
            "ai_message": ai_message
        }

    def close(self) -> None:
        """接続を閉じる"""
        self.graph.close()
