"""SQSメッセージ処理のメインロジック"""
import json
from typing import Any
from domains.chunking import chunking
from domains.vector_store import ConversationVectorStore
from domains.graph_store import ConversationGraphStore
from utils import sanitize_json_string

def process_message(message: dict[str, Any]) -> None:
    """
    SQSメッセージを処理して表示する

    Args:
        message: SQSメッセージ
            - MessageId: メッセージID（表示不要）
            - Body: JSON文字列（これをパースして表示）
            - Attributes: 属性情報（表示不要）
    """
    try:
        # Body文字列から制御文字を削除してJSONパース
        body_str = sanitize_json_string(message["Body"])
        body = json.loads(body_str)

        # 基本情報を表示
        print("=" * 60)
        print(f"ユーザーID: {body.get('user_id', 'N/A')}")
        print(f"セッションID: {body.get('session_id', 'N/A')}")
        print(f"処理時刻: {body.get('processed_at', 'N/A')}")
        print(f"イベントタイプ: {body.get('event_type', 'N/A')}")
        print("=" * 60)

        # 会話履歴をチャンキング
        history = body.get("History", [])
        if history:
            # chunking関数用にデータを変換
            formatted_history = [
                {
                    "type": h.get("type"),
                    "content": h.get("data", {}).get("content", "")
                }
                for h in history
            ]

            # チャンキング実行
            chunks = chunking(formatted_history)

            print(f"\n[チャンク: {(chunks)}]")
            print(f"\n[チャンク数: {len(chunks)}]")
            print("-" * 60)

            # OpenSearchへの保存
            user_id = body.get('user_id', 'unknown')
            session_id = body.get('session_id', 'unknown')
            processed_at = body.get('processed_at', '')

            # 初期化
            vector_store = ConversationVectorStore()
            graph_store = ConversationGraphStore(
                user_id=user_id,
                session_id=session_id
            )

            try:
                # 各チャンクを保存
                for idx, chunk in enumerate(chunks, 1):
                    print(f"\nチャンク {idx} 処理中...")

                    # 1. メモリIDを生成
                    memory_id = f"{user_id}_{session_id}_chunk{idx}"

                    # 2. チャンクをテキスト結合
                    combined_text = f"Human: {chunk['human']}\nAI: {chunk['ai']}"

                    # 3. OpenSearchに保存（ベクトル検索用）
                    print("  → OpenSearchに保存中...")
                    vector_store.save_memory(
                        memory_id=memory_id,
                        user_id=user_id,
                        session_id=session_id,
                        combined_text=combined_text,
                        last_updated_at=processed_at
                    )

                    # 4. LLMGraphTransformer経由でNeptuneに保存（エンティティと関係性を自動抽出）
                    print("  → LLMGraphTransformer経由でNeptuneに保存中（エンティティ自動抽出）...")
                    result = graph_store.add_conversation(
                        human_message=chunk['human'],
                        ai_message=chunk['ai'],
                        memory_id=memory_id,
                        last_updated_at=processed_at
                    )

                    # 5. 表示
                    print(f"\nチャンク {idx}: 保存完了")
                    print(f"  👤 Human: {chunk['human']}")
                    print(f"  🤖 AI: {chunk['ai']}")
                    print(f"  📊 抽出されたエンティティ: {result.get('entities', [])}")
                    print(f"  🔗 抽出されたトリプル: {result.get('triplets', [])}")

                print("\n" + "-" * 60)
            finally:
                # 接続を確実にクローズ
                graph_store.close()
        else:
            print("\n会話履歴がありません")

        print("\n" + "=" * 60)
        print("処理完了")
        print("=" * 60 + "\n")

    except json.JSONDecodeError as e:
        print(f"JSONパースエラー: {e}")
    except Exception as e:
        print(f"処理エラー: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
