"""Neptune Graph for LangChain integration"""
import os
from typing import Any
from gremlin_python.driver import client, serializer


class NeptuneGraph:
    """
    LangChain互換のNeptuneグラフクラス

    LangChainのGraphインターフェースに準拠し、
    Amazon Neptune (Gremlin) をバックエンドとして使用
    """

    def __init__(self, neptune_endpoint: str | None = None):
        """
        初期化

        Args:
            neptune_endpoint: NeptuneエンドポイントURL
        """
        endpoint = neptune_endpoint or os.getenv(
            "NEPTUNE_ENDPOINT",
            "wss://your-neptune-endpoint:8182/gremlin"
        )

        self.client = client.Client(
            endpoint,
            "g",
            message_serializer=serializer.GraphBinarySerializersV1()
        )

    @staticmethod
    def _escape(value: str) -> str:
        """
        Gremlin文字列用のエスケープ処理

        Args:
            value: エスケープする値

        Returns:
            エスケープされた値
        """
        if value is None:
            return ""
        return (str(value)
            .replace("\\", "\\\\")
            .replace("'", "\\'")
            .replace("\n", "\\n")
            .replace("\r", "\\r")
            .replace("\t", "\\t"))

    def query(self, query_string: str) -> list[dict[str, Any]]:
        """
        Gremlinクエリを実行

        Args:
            query_string: Gremlinクエリ文字列

        Returns:
            クエリ結果のリスト
        """
        try:
            result = self.client.submit(query_string).all().result()
            return result if result else []
        except Exception as e:
            print(f"Query error: {e}")
            return []

    def clear(self) -> None:
        """全てのノードとエッジを削除（開発/テスト用）"""
        drop_query = "g.V().drop()"
        self.query(drop_query)

    def close(self) -> None:
        """接続を閉じる"""
        self.client.close()

    # ======================================================================
    # LLMGraphTransformer対応（エンティティとリレーション保存）
    # ======================================================================

    def add_graph_nodes(
        self,
        nodes: list[Any],
        user_id: str | None = None,
        session_id: str | None = None,
        memory_id: str | None = None,
        timestamp: str | None = None
    ) -> None:
        """
        LLMGraphTransformerで抽出されたノードをNeptuneに追加

        Args:
            nodes: LLMGraphTransformerで抽出されたノードリスト
            user_id: ユーザーID（オプション）
            session_id: セッションID（オプション）
            memory_id: メモリID（オプション）
            timestamp: タイムスタンプ（オプション）
        """
        for node in nodes:
            node_id = self._escape(node.id)
            node_type = self._escape(node.type) if hasattr(node, 'type') else "Entity"

            # ノードが存在するか確認
            check_query = f"""
            g.V().has('{node_type}', 'id', '{node_id}').hasNext()
            """
            exists = self.query(check_query)

            if not exists or not exists[0]:
                # プロパティを構築
                properties = [
                    f".property('id', '{node_id}')",
                    f".property('name', '{node_id}')"
                ]

                if user_id:
                    user_id_esc = self._escape(user_id)
                    properties.append(f".property('user_id', '{user_id_esc}')")

                if session_id:
                    session_id_esc = self._escape(session_id)
                    properties.append(f".property('session_id', '{session_id_esc}')")

                if memory_id:
                    memory_id_esc = self._escape(memory_id)
                    properties.append(f".property('memory_id', '{memory_id_esc}')")

                if timestamp:
                    timestamp_esc = self._escape(timestamp)
                    properties.append(f".property('timestamp', '{timestamp_esc}')")

                # ノード作成
                create_query = f"""
                g.addV('{node_type}')
                  {"".join(properties)}
                """
                self.query(create_query)

    def add_graph_relationships(self, relationships: list[Any]) -> None:
        """
        GraphExtractorで抽出されたリレーションをNeptuneに追加

        Args:
            relationships: GraphExtractorで抽出されたリレーションリスト
                          (LangChain標準のRelationship: source/targetはNode型)
        """
        for rel in relationships:
            # LangChain標準形式: rel.source, rel.target (Node型), rel.type (str)
            source_id = self._escape(rel.source.id)
            target_id = self._escape(rel.target.id)
            rel_type = self._escape(rel.type)

            # ノードタイプを取得（Nodeオブジェクトから直接取得）
            source_type = self._escape(rel.source.type) if hasattr(rel.source, 'type') else "Entity"
            target_type = self._escape(rel.target.type) if hasattr(rel.target, 'type') else "Entity"

            # リレーションの存在確認
            check_edge_query = f"""
            g.V().has('{source_type}', 'id', '{source_id}')
              .out('{rel_type}')
              .has('{target_type}', 'id', '{target_id}')
              .hasNext()
            """
            edge_exists = self.query(check_edge_query)

            if not edge_exists or not edge_exists[0]:
                create_edge_query = f"""
                g.V().has('{source_type}', 'id', '{source_id}')
                  .addE('{rel_type}')
                  .to(V().has('{target_type}', 'id', '{target_id}'))
                """
                self.query(create_edge_query)

    def add_memory_node(
        self,
        memory_id: str,
        conversation_text: str,
        user_id: str | None = None,
        session_id: str | None = None,
        timestamp: str | None = None
    ) -> None:
        """
        会話本文を保存するMemoryノードを作成

        Args:
            memory_id: メモリID
            conversation_text: 会話本文
            user_id: ユーザーID（オプション）
            session_id: セッションID（オプション）
            timestamp: タイムスタンプ（オプション）
        """
        memory_id_esc = self._escape(memory_id)
        conversation_text_esc = self._escape(conversation_text)

        # Memoryノードが既に存在するか確認
        check_query = f"""
        g.V().has('Memory', 'memory_id', '{memory_id_esc}').hasNext()
        """
        exists = self.query(check_query)

        if not exists or not exists[0]:
            # プロパティを構築
            properties = [
                f".property('memory_id', '{memory_id_esc}')",
                f".property('conversation_text', '{conversation_text_esc}')"
            ]

            if user_id:
                user_id_esc = self._escape(user_id)
                properties.append(f".property('user_id', '{user_id_esc}')")

            if session_id:
                session_id_esc = self._escape(session_id)
                properties.append(f".property('session_id', '{session_id_esc}')")

            if timestamp:
                timestamp_esc = self._escape(timestamp)
                properties.append(f".property('timestamp', '{timestamp_esc}')")

            # Memoryノード作成
            create_query = f"""
            g.addV('Memory')
              {"".join(properties)}
            """
            self.query(create_query)

    def add_entity_to_memory_relationship(
        self,
        entity_id: str,
        entity_type: str,
        memory_id: str
    ) -> None:
        """
        エンティティからMemoryノードへのリレーションを作成

        Args:
            entity_id: エンティティID
            entity_type: エンティティタイプ
            memory_id: メモリID
        """
        entity_id_esc = self._escape(entity_id)
        entity_type_esc = self._escape(entity_type)
        memory_id_esc = self._escape(memory_id)

        # リレーションの存在確認
        check_edge_query = f"""
        g.V().has('{entity_type_esc}', 'id', '{entity_id_esc}')
          .out('抽出元')
          .has('Memory', 'memory_id', '{memory_id_esc}')
          .hasNext()
        """
        edge_exists = self.query(check_edge_query)

        if not edge_exists or not edge_exists[0]:
            # エンティティ -> Memory のリレーション作成
            create_edge_query = f"""
            g.V().has('{entity_type_esc}', 'id', '{entity_id_esc}')
              .addE('抽出元')
              .to(V().has('Memory', 'memory_id', '{memory_id_esc}'))
            """
            self.query(create_edge_query)
