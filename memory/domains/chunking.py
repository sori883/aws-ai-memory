"""会話履歴を分割する"""
from typing import Any


def chunking(history: list[dict[str, Any]]) -> list[dict[str, str]]:
    """
    会話履歴をhuman→aiのペア単位で分割

    Args:
        history: 会話履歴（typeとcontentを含む辞書のリスト）

    Returns:
        会話ペアの辞書リスト
        [{'human': str, 'ai': str}, ...]
    """
    pairs = []
    i = 0

    while i < len(history):
        if history[i]["type"] == "human":
            human_content = history[i]["content"]

            if i + 1 < len(history) and history[i + 1]["type"] == "ai":
                ai_content = history[i + 1]["content"]
                pairs.append({
                    'human': human_content,
                    'ai': ai_content
                })
                i += 2
            else:
                pairs.append({
                    'human': human_content,
                    'ai': ''
                })
                i += 1
        else:
            i += 1

    return pairs
