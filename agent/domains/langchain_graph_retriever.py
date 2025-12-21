"""LangChain Knowledge Graph を使ったグラフ検索モジュール"""
import os
from datetime import datetime
from langchain_aws import ChatBedrock
from domains.neptune_graph import NeptuneGraph
from pydantic import BaseModel, Field


class QueryGraphData(BaseModel):
    """クエリから抽出されたグラフデータ"""

    entities: list[str] = Field(
        default_factory=list,
        description="抽出されたエンティティ名のリスト"
    )
    relationships: list[dict[str, str]] = Field(
        default_factory=list,
        description="抽出されたリレーションシップのリスト [{source: str, target: str, type: str}]"
    )


class LangChainGraphRetriever:
    """
    LangChain Knowledge Graph を使用したグラフ検索

    エンティティとリレーションをベースとしたシンプルなグラフ構造を活用
    """

    def __init__(self):
        """初期化"""
        self.endpoint = os.getenv("NEPTUNE_ENDPOINT")
        self.port = os.getenv("NEPTUNE_PORT", "8182")

        if not self.endpoint:
            print("[LangChainGraphRetriever] Warning: NEPTUNE_ENDPOINT not set")
            self.graph = None
            return

        try:
            # NeptuneGraphインスタンスを作成
            endpoint_url = f'wss://{self.endpoint}:{self.port}/gremlin'
            self.graph = NeptuneGraph(neptune_endpoint=endpoint_url)
            print(f"[LangChainGraphRetriever] Connected to {endpoint_url}")
        except Exception as e:
            print(f"[LangChainGraphRetriever] Connection failed: {e}")
            self.graph = None

        # LLM初期化（エンティティ抽出用）
        self.llm = ChatBedrock(
            model_id="anthropic.claude-3-haiku-20240307-v1:0",
            model_kwargs={"temperature": 0, "max_tokens": 500}
        )

    def search_relevant_memories(
        self,
        query: str,
        user_id: str,
        k: int = 3
    ) -> list[tuple[str, float]]:
        """
        ユーザーの質問に関連する会話の記憶を検索

        Args:
            query: ユーザーの質問
            user_id: ユーザーID
            k: 取得する記憶の数

        Returns:
            (会話本文, スコア)のタプルリスト
        """
        try:
            if not self.graph:
                print("[LangChainGraphRetriever] No connection available")
                return []

            # 1. LLMでクエリからエンティティとリレーションを抽出
            print(f"[LangChainGraphRetriever] === グラフ抽出開始 ===")
            graph_data = self._extract_graph_from_query(query)
            print(f"[LangChainGraphRetriever] 抽出されたエンティティ ({len(graph_data.entities)}件): {graph_data.entities}")
            print(f"[LangChainGraphRetriever] 抽出されたリレーション ({len(graph_data.relationships)}件):")
            for i, rel in enumerate(graph_data.relationships, 1):
                print(f"  {i}. {rel['source']} --[{rel['type']}]--> {rel['target']}")

            if not graph_data.entities and not graph_data.relationships:
                print("[LangChainGraphRetriever] グラフデータなし → 空のリストを返します")
                return []

            # 2. Entityベースで検索し、Memoryから会話本文を取得
            memory_scores = {}  # {conversation_text: score}

            # 2-1. エンティティベースの検索
            print(f"\n[LangChainGraphRetriever] === エンティティベース検索 ===")
            for entity in graph_data.entities:
                print(f"[LangChainGraphRetriever] 検索: エンティティ「{entity}」")
                memory_infos = self._search_entities_by_name(entity, user_id)
                print(f"  → {len(memory_infos)}件の記憶を発見")

                for conversation_text, score in memory_infos:
                    if conversation_text in memory_scores:
                        memory_scores[conversation_text] += score
                    else:
                        memory_scores[conversation_text] = score

            # 2-2. リレーションベースの検索
            print(f"\n[LangChainGraphRetriever] === リレーションベース検索 ===")
            for rel in graph_data.relationships:
                print(f"[LangChainGraphRetriever] 検索: {rel['source']} --[{rel['type']}]--> {rel['target']}")
                memory_infos = self._search_entities_by_relationship(
                    rel["source"],
                    rel["type"],
                    rel["target"],
                    user_id
                )
                print(f"  → {len(memory_infos)}件の記憶を発見")

                for conversation_text, score in memory_infos:
                    # リレーションマッチは高スコア
                    if conversation_text in memory_scores:
                        memory_scores[conversation_text] += score * 1.2
                    else:
                        memory_scores[conversation_text] = score * 1.2

            # 3. スコアで正規化してソート
            print(f"\n[LangChainGraphRetriever] === スコアリング結果 ===")
            if not memory_scores:
                print("[LangChainGraphRetriever] 記憶が見つかりませんでした")
                return []

            print(f"[LangChainGraphRetriever] 発見したユニーク記憶数: {len(memory_scores)}件")

            # スコアを0～1に正規化
            max_score = max(memory_scores.values()) if memory_scores else 1.0
            normalized_memories = [
                (text, min(score / max_score, 1.0))
                for text, score in memory_scores.items()
            ]

            # スコア順にソート
            normalized_memories.sort(key=lambda x: x[1], reverse=True)

            # 上位k件を返す
            top_k = normalized_memories[:k]
            print(f"\n[LangChainGraphRetriever] === 検索完了: 上位{len(top_k)}件を返却 ===")

            return top_k

        except Exception as e:
            print(f"[LangChainGraphRetriever] Error searching entities: {e}")
            import traceback
            traceback.print_exc()
            return []


    def _extract_graph_from_query(self, query: str) -> QueryGraphData:
        """
        LLMを使ってクエリからエンティティとリレーションを抽出

        Args:
            query: ユーザーの質問

        Returns:
            抽出されたグラフデータ（エンティティとリレーション）
        """
        from langchain_core.messages import SystemMessage, HumanMessage

        system_prompt = """あなたは質問から重要なエンティティとリレーションを抽出する専門家です。

ユーザーの質問から、過去の会話履歴を検索するための知識グラフ構造を抽出してください。

# 抽出原則

## エンティティ（Entities）
1. **基本的で汎用的な実体（エンティティ）** または **概念（コンセプト）** を抽出
2. テキストに明示的に記載されている情報のみを抽出
3. 一般的すぎる単語（「こと」「もの」など）は避ける
4. 質問の核心となるキーワードのみを抽出（3～5個程度）
5. 同じ実体が複数の表現で言及される場合は、最も完全な識別名に統一

抽出対象の例：
- 実体：人物、組織、場所、物、製品など
- 概念：技術、活動、感情、トピックなど

## リレーションシップ（Relationships）
1. エンティティ間の**一般的かつ永続的な関係**を抽出
2. 一時的・特定的な関係を避け、**時代や文脈に左右されない表現**を使用
3. リレーションシップのtypeは日本語で表現
4. **部分的なリレーション抽出も可能**:
   - source、type、targetの全てが明確な場合 → 全て指定
   - 一部が不明確な場合 → 不明確な部分には`<UNKNOWN>`を使用
   - 例: 「彼氏について」→ `{"source": "彼氏", "type": "<UNKNOWN>", "target": "<UNKNOWN>"}`
   - 例: 「話した内容は？」→ `{"source": "<UNKNOWN>", "type": "話した", "target": "<UNKNOWN>"}`
5. テキストに明示的に記載されている関係のみを抽出（推測しない）

重要：
- 抽出したエンティティ名は、保存時と同じ表現を使用すること
- 肩書きや詳細な分類は避け、シンプルで永続的な名前にすること
- 不明確な部分は`<UNKNOWN>`で明示する

# 出力形式

JSON形式で以下の構造で返してください：
{
  "entities": ["エンティティ1", "エンティティ2", ...],
  "relationships": [
    {"source": "エンティティ1", "type": "関係タイプ", "target": "エンティティ2"},
    ...
  ]
}

# 例

質問: "太郎さんとカフェで話したAIの話題を教えて"
→ {
  "entities": ["太郎", "カフェ", "AI"],
  "relationships": [
    {"source": "太郎", "type": "話した", "target": "AI"},
    {"source": "太郎", "type": "いた", "target": "カフェ"}
  ]
}

質問: "最近勉強したプログラミングの内容は？"
→ {
  "entities": ["勉強", "プログラミング"],
  "relationships": [
    {"source": "勉強", "type": "対象", "target": "プログラミング"}
  ]
}

質問: "彼氏について教えて"
→ {
  "entities": ["彼氏"],
  "relationships": [
    {"source": "彼氏", "type": "<UNKNOWN>", "target": "<UNKNOWN>"}
  ]
}

質問: "話した内容は？"
→ {
  "entities": [],
  "relationships": [
    {"source": "<UNKNOWN>", "type": "話した", "target": "<UNKNOWN>"}
  ]
}"""

        user_prompt = f"""以下の質問からエンティティとリレーションを抽出してください：

質問: {query}"""

        try:
            # Structured Outputを使用してLLMに問い合わせ
            structured_llm = self.llm.with_structured_output(QueryGraphData)
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt)
            ]
            graph_data = structured_llm.invoke(messages)
            return graph_data

        except Exception as e:
            print(f"[LangChainGraphRetriever] Graph extraction failed: {e}")
            import traceback
            traceback.print_exc()
            # フォールバック: クエリから単純に名詞を抽出（簡易版）
            entities = self._simple_entity_extraction(query)
            return QueryGraphData(entities=entities, relationships=[])

    def _simple_entity_extraction(self, query: str) -> list[str]:
        """
        簡易的なエンティティ抽出（LLM失敗時のフォールバック）

        Args:
            query: クエリ文字列

        Returns:
            抽出されたエンティティリスト
        """
        # 簡易的な処理: スペース・句読点で分割
        import re
        words = re.findall(r'[\w]+', query)
        # 2文字以上の単語のみ
        entities = [w for w in words if len(w) >= 2][:5]
        return entities

    def _search_entities_by_name(
        self,
        entity_name: str,
        user_id: str
    ) -> list[tuple[str, float]]:
        """
        エンティティ名でEntityノードを検索し、関連するMemoryの会話本文を取得

        Args:
            entity_name: エンティティ名
            user_id: ユーザーID

        Returns:
            (conversation_text, score)のリスト
        """
        entity_name_esc = self.graph._escape(entity_name)
        user_id_esc = self.graph._escape(user_id)

        # user_idでフィルタリングしながらEntityを検索
        query = f"""
        g.V()
          .has('user_id', '{user_id_esc}')
          .has('name', '{entity_name_esc}')
          .limit(5)
          .project('name', 'type', 'timestamp')
          .by('name')
          .by(label)
          .by(coalesce(values('timestamp'), constant('')))
        """

        try:
            results = self.graph.query(query)
            memory_infos = []

            for result in results:
                name = result.get('name', '')
                entity_type = result.get('type', 'Entity')
                timestamp = result.get('timestamp', '')

                # エンティティからMemoryノードを取得
                memories = self.graph.get_memory_from_entity(name, entity_type, user_id)

                for memory in memories:
                    conversation_text = memory.get('conversation_text', '')
                    memory_timestamp = memory.get('timestamp', '') or timestamp

                    if not conversation_text:
                        continue

                    # 基本スコア + タイムスタンプボーナス
                    base_score = 0.7
                    time_bonus = self._calculate_time_bonus(memory_timestamp)
                    score = base_score + time_bonus

                    memory_infos.append((conversation_text, score))

            return memory_infos

        except Exception as e:
            print(f"[LangChainGraphRetriever] エンティティ検索エラー: {e}")
            import traceback
            traceback.print_exc()
            return []

    def _search_entities_by_relationship(
        self,
        source: str,
        rel_type: str,
        target: str,
        user_id: str
    ) -> list[tuple[str, float]]:
        """
        リレーションでEntityノードを検索し、関連するMemoryの会話本文を取得

        Args:
            source: リレーションの始点エンティティ名（<UNKNOWN>可）
            rel_type: リレーションタイプ（<UNKNOWN>可）
            target: リレーションの終点エンティティ名（<UNKNOWN>可）
            user_id: ユーザーID

        Returns:
            (conversation_text, score)のリスト
        """
        user_id_esc = self.graph._escape(user_id)

        # <UNKNOWN>でない条件を収集
        has_source = source and source != "<UNKNOWN>"
        has_type = rel_type and rel_type != "<UNKNOWN>"
        has_target = target and target != "<UNKNOWN>"

        specified_count = sum([has_source, has_type, has_target])

        if specified_count == 0:
            return []

        # クエリを構築
        if has_source and has_type and has_target:
            # 完全一致検索
            source_esc = self.graph._escape(source)
            target_esc = self.graph._escape(target)
            rel_type_esc = self.graph._escape(rel_type)

            query = f"""
            g.V()
              .has('user_id', '{user_id_esc}')
              .has('name', '{source_esc}').as('source')
              .outE('{rel_type_esc}')
              .inV()
              .has('name', '{target_esc}').as('target')
              .select('source', 'target')
              .by(project('name', 'type', 'timestamp')
                   .by('name')
                   .by(label)
                   .by(coalesce(values('timestamp'), constant(''))))
              .limit(5)
            """

            try:
                results = self.graph.query(query)
                memory_infos = []

                for result in results:
                    # sourceとtargetのデータを取得
                    source_data = result.get('source', {})
                    target_data = result.get('target', {})

                    # タイムスタンプを取得（sourceとtargetの新しい方を使用）
                    source_timestamp = source_data.get('timestamp', '') if isinstance(source_data, dict) else ''
                    target_timestamp = target_data.get('timestamp', '') if isinstance(target_data, dict) else ''

                    if source_timestamp and target_timestamp:
                        timestamp = max(source_timestamp, target_timestamp)
                    elif source_timestamp:
                        timestamp = source_timestamp
                    elif target_timestamp:
                        timestamp = target_timestamp
                    else:
                        timestamp = ''

                    # sourceとtargetの両方からMemoryを取得
                    all_memories = []

                    # sourceからMemory取得
                    if isinstance(source_data, dict):
                        source_name = source_data.get('name', '')
                        source_type = source_data.get('type', 'Entity')
                        if source_name:
                            source_memories = self.graph.get_memory_from_entity(source_name, source_type, user_id)
                            all_memories.extend(source_memories)

                    # targetからMemory取得
                    if isinstance(target_data, dict):
                        target_name = target_data.get('name', '')
                        target_type = target_data.get('type', 'Entity')
                        if target_name:
                            target_memories = self.graph.get_memory_from_entity(target_name, target_type, user_id)
                            all_memories.extend(target_memories)

                    # 重複排除（memory_idで）
                    seen_memory_ids = set()
                    for memory in all_memories:
                        memory_id = memory.get('memory_id', '')
                        if memory_id in seen_memory_ids:
                            continue
                        seen_memory_ids.add(memory_id)

                        conversation_text = memory.get('conversation_text', '')
                        memory_timestamp = memory.get('timestamp', '') or timestamp

                        if not conversation_text:
                            continue

                        # 基本スコア + タイムスタンプボーナス
                        base_score = 1.0  # 完全一致は高スコア
                        time_bonus = self._calculate_time_bonus(memory_timestamp)
                        score = base_score + time_bonus

                        memory_infos.append((conversation_text, score))

                return memory_infos

            except Exception as e:
                print(f"[LangChainGraphRetriever] リレーション検索エラー: {e}")
                import traceback
                traceback.print_exc()
                return []

        elif has_source or has_target:
            # 部分一致検索（sourceまたはtargetのみ）
            entity_name = source if has_source else target
            return self._search_entities_by_name(entity_name, user_id)

        return []

    def _calculate_time_bonus(self, timestamp: str) -> float:
        """
        タイムスタンプから新しさボーナスを計算

        Args:
            timestamp: ISO形式のタイムスタンプ

        Returns:
            ボーナススコア（0～0.3）
        """
        if not timestamp:
            return 0.0

        try:
            memory_time = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            now = datetime.now(memory_time.tzinfo)

            # 時間差（日数）
            time_diff = (now - memory_time).total_seconds() / 86400  # 日数に変換

            # 新しいほど高いボーナス（最大0.3、30日で0に）
            if time_diff < 1:
                return 0.3  # 1日以内
            elif time_diff < 7:
                return 0.2  # 1週間以内
            elif time_diff < 30:
                return 0.1  # 1ヶ月以内
            else:
                return 0.0

        except Exception as e:
            print(f"[LangChainGraphRetriever] タイムスタンプ解析エラー: {e}")
            return 0.0

    def close(self):
        """接続を閉じる"""
        if hasattr(self, 'graph') and self.graph:
            self.graph.close()
