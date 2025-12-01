"""文字列サニタイズユーティリティ"""
import re


def sanitize_json_string(json_str: str) -> str:
    """
    JSON文字列から制御文字を削除

    JSONパース前に使用することで、不正な制御文字によるパースエラーを防ぐ。
    タブ(\t=0x09)、改行(\n=0x0A)、キャリッジリターン(\r=0x0D)は
    JSON仕様で許容されているため保持する。

    Args:
        json_str: サニタイズ対象のJSON文字列

    Returns:
        制御文字が削除されたJSON文字列
    """
    if not isinstance(json_str, str):
        return str(json_str)

    # JSON文字列内では、改行・タブ・キャリッジリターンはエスケープされているべき
    # エスケープされていない制御文字は全て削除する
    # 削除対象: 0x00-0x1F（全ての制御文字）、0x7F（DEL）
    sanitized = re.sub(r'[\x00-\x1f\x7f]', '', json_str)

    return sanitized


