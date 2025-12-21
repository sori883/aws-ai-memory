"""Neptune Graph for LangChain integration"""
import os
from typing import Any
from gremlin_python.driver import client, serializer
from langchain_community.graphs import NetworkxEntityGraph


class NeptuneGraph(NetworkxEntityGraph):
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
        # 親クラスの初期化
        super().__init__()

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

    def add_triple(self, subject: str, predicate: str, obj: str) -> None:
        """
        トリプル（主語-述語-目的語）を追加
        LangChain ConversationKGMemoryとの互換性のため

        Args:
            subject: 主語（エンティティ名）
            predicate: 述語（関係タイプ）
            obj: 目的語（エンティティ名）
        """
        subject_esc = self._escape(subject)
        predicate_esc = self._escape(predicate)
        obj_esc = self._escape(obj)

        # 主語ノードを作成または取得
        self._ensure_node_exists(subject_esc, "Entity")

        # 目的語ノードを作成または取得
        self._ensure_node_exists(obj_esc, "Entity")

        # エッジ（関係）を作成
        self._add_edge(subject_esc, predicate_esc, obj_esc)

    def _ensure_node_exists(self, node_name: str, node_type: str = "Entity") -> None:
        """
        ノードが存在することを確認（存在しない場合は作成）

        Args:
            node_name: ノード名
            node_type: ノードタイプ
        """
        check_query = f"""
        g.V().has('{node_type}', 'name', '{node_name}').hasNext()
        """
        exists = self.query(check_query)

        if not exists or not exists[0]:
            create_query = f"""
            g.addV('{node_type}')
              .property('name', '{node_name}')
              .property('id', '{node_type}:{node_name}')
            """
            self.query(create_query)

    def _add_edge(self, from_name: str, edge_label: str, to_name: str) -> None:
        """
        エッジ（関係）を追加

        Args:
            from_name: 始点ノード名
            edge_label: エッジラベル
            to_name: 終点ノード名
        """
        # エッジの存在確認
        check_edge_query = f"""
        g.V().has('Entity', 'name', '{from_name}')
          .out('{edge_label}')
          .has('Entity', 'name', '{to_name}')
          .hasNext()
        """
        edge_exists = self.query(check_edge_query)

        if not edge_exists or not edge_exists[0]:
            create_edge_query = f"""
            g.V().has('Entity', 'name', '{from_name}')
              .addE('{edge_label}')
              .to(V().has('Entity', 'name', '{to_name}'))
            """
            self.query(create_edge_query)

    def get_triples(self, entity: str) -> list[tuple[str, str, str]]:
        """
        特定のエンティティに関連するトリプルを取得

        Args:
            entity: エンティティ名

        Returns:
            トリプルのリスト [(subject, predicate, object), ...]
        """
        entity_esc = self._escape(entity)

        # 出力エッジ（エンティティが主語）
        outgoing_query = f"""
        g.V().has('Entity', 'name', '{entity_esc}')
          .outE().as('edge')
          .inV().as('target')
          .select('edge', 'target')
          .by(label)
          .by('name')
        """

        outgoing_results = self.query(outgoing_query)
        triples = []

        for result in outgoing_results:
            if isinstance(result, dict):
                predicate = result.get('edge', '')
                obj = result.get('target', '')
                triples.append((entity, predicate, obj))

        # 入力エッジ（エンティティが目的語）
        incoming_query = f"""
        g.V().has('Entity', 'name', '{entity_esc}')
          .inE().as('edge')
          .outV().as('source')
          .select('edge', 'source')
          .by(label)
          .by('name')
        """

        incoming_results = self.query(incoming_query)

        for result in incoming_results:
            if isinstance(result, dict):
                predicate = result.get('edge', '')
                subject = result.get('source', '')
                triples.append((subject, predicate, entity))

        return triples

    def get_entity_knowledge(self, entity: str, depth: int = 2) -> list[str]:
        """
        エンティティに関する知識を取得（LangChain互換）

        Args:
            entity: エンティティ名
            depth: 探索深度

        Returns:
            関係性の文字列リスト ["subject -> predicate -> object", ...]
        """
        triples = self.get_triples(entity)
        knowledge = []

        for subject, predicate, obj in triples:
            knowledge.append(f"{subject} -> {predicate} -> {obj}")

        return knowledge

    def get_memory_from_entity(
        self,
        entity_name: str,
        entity_type: str,
        user_id: str
    ) -> list[dict[str, Any]]:
        """
        エンティティから抽出元のMemoryノードを取得

        Args:
            entity_name: エンティティ名
            entity_type: エンティティタイプ
            user_id: ユーザーID

        Returns:
            Memoryノード情報のリスト [{"conversation_text": str, "memory_id": str, "timestamp": str}, ...]
        """
        entity_name_esc = self._escape(entity_name)
        entity_type_esc = self._escape(entity_type)
        user_id_esc = self._escape(user_id)

        # エンティティから「抽出元」リレーションを辿ってMemoryノードを取得
        query = f"""
        g.V()
          .has('{entity_type_esc}', 'id', '{entity_name_esc}')
          .has('user_id', '{user_id_esc}')
          .out('抽出元')
          .hasLabel('Memory')
          .project('conversation_text', 'memory_id', 'timestamp')
          .by(coalesce(values('conversation_text'), constant('')))
          .by(coalesce(values('memory_id'), constant('')))
          .by(coalesce(values('timestamp'), constant('')))
        """

        try:
            results = self.query(query)
            memories = []

            for result in results:
                if isinstance(result, dict):
                    memories.append({
                        'conversation_text': result.get('conversation_text', ''),
                        'memory_id': result.get('memory_id', ''),
                        'timestamp': result.get('timestamp', '')
                    })

            return memories

        except Exception as e:
            print(f"[NeptuneGraph] Memory取得エラー: {e}")
            import traceback
            traceback.print_exc()
            return []

    def clear(self) -> None:
        """全てのノードとエッジを削除（開発/テスト用）"""
        drop_query = "g.V().drop()"
        self.query(drop_query)

    def close(self) -> None:
        """接続を閉じる"""
        self.client.close()
