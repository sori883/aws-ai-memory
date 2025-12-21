import os
from datetime import datetime, timezone, timedelta

from typing import Any, Generator
from langchain_aws import ChatBedrock
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_community.chat_message_histories import DynamoDBChatMessageHistory
from langgraph.graph import START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from typing_extensions import TypedDict
from dotenv import load_dotenv
import boto3
from domains.vector_retriever import VectorRetriever
from domains.langchain_graph_retriever import LangChainGraphRetriever
from prompt_template import create_system_prompt

load_dotenv()

llm = ChatBedrock(
  model=os.getenv("MODEL_ID"),
  streaming=True
)


# Define graph state
class State(TypedDict):
  user_prompt: str
  response: str


# Define the node
def invoke_llm(state: State) -> dict:
  # Bedrockに問い合わせ
  print(f"[invoke_llm] Prompt: {state['user_prompt']}")
  response = llm.invoke(state["user_prompt"])
  return {"response": response.content}


def build_graph() -> CompiledStateGraph:
  # グラフ構築
  builder = StateGraph(State)
  builder.add_edge(START, "invoke_llm")
  builder.add_node("invoke_llm", invoke_llm)
  return builder.compile()


def set_session_metadata(user_id: str, session_id: str) -> None:
  """
  DynamoDBのセッションにメタデータ（processed, last_updated_at）を設定する

  Args:
    user_id: ユーザーID
    session_id: セッションID
  """
  dynamodb = boto3.client('dynamodb', region_name=os.getenv("AWS_DEFAULT_REGION"))
  table_name = os.getenv("DYNAMODB_TABLE_NAME")

  # JST (UTC+9) のタイムスタンプを生成
  jst = timezone(timedelta(hours=9))
  current_time = datetime.now(jst).strftime('%Y-%m-%dT%H:%M:%S+09:00')

  try:
    dynamodb.update_item(
      TableName=table_name,
      Key={
        'user_id': {'S': user_id},
        'session_id': {'S': session_id}
      },
      UpdateExpression='SET #processed = :processed, #last_updated_at = :timestamp',
      ExpressionAttributeNames={
        '#processed': 'processed',
        '#last_updated_at': 'last_updated_at'
      },
      ExpressionAttributeValues={
        ':processed': {'S': 'false'},
        ':timestamp': {'S': current_time}
      }
    )
    print(f"[set_session_metadata] Set metadata for session {session_id}: processed=false")
  except Exception as e:
    print(f"[set_session_metadata] Error setting metadata: {e}")


def stream_graph(user_prompt: str, session_id: str, user_id: str) -> Generator[str, Any, None]:
  # ユーザーのプロンプトをログ出力
  print(f"[UserPrompt] {user_prompt}")

  # DynamoDBのメッセージ履歴（短期記憶）
  memory = DynamoDBChatMessageHistory(
    table_name=os.getenv("DYNAMODB_TABLE_NAME"),
    session_id=session_id,
    key={"user_id": user_id, "session_id": session_id}
  )

  # 過去の会話履歴を取得（短期記憶）
  # セッションIDが同じだと取得出来る
  short_term_messages = list(memory.messages)
  print(f"[ShortTermMemory] Retrieved {len(short_term_messages)} messages from DynamoDB")

  # 短期記憶をフォーマット
  def format_short_term_memory(messages: list) -> str:
    """短期記憶（最近の会話）をフォーマット"""
    if not messages:
      return "（まだ会話履歴がありません）"

    formatted = []
    for msg in messages:
      if isinstance(msg, HumanMessage):
        formatted.append(f"ユーザー: {msg.content}")
      elif isinstance(msg, AIMessage):
        formatted.append(f"あなた: {msg.content}")

    return "\n".join(formatted)

  short_term_memory_text = format_short_term_memory(short_term_messages)
  print(f"[ShortTermMemory] Formatted memory text:\n{short_term_memory_text}")

  # OpenSearchとNeptuneDBから関連する長期記憶を取得（RAG）
  vector_memories_with_scores = []
  graph_memories_with_scores = []

  try:
    # ベクトルストア（OpenSearch）から取得
    vector_retriever = VectorRetriever()
    vector_memories_with_scores = vector_retriever.search_relevant_memories(
      query=user_prompt,
      user_id=user_id,
      k=3
    )
    print(f"[VectorStore] Retrieved {len(vector_memories_with_scores)} memories")
    for i, (mem_text, score) in enumerate(vector_memories_with_scores, 1):
      print(f"[VectorStore] Memory V{i} (score={score:.4f}): {mem_text[:80]}...")

    # グラフデータベース（Neptune）から取得
    # LangChain Knowledge Graph Memoryを使用
    graph_retriever = LangChainGraphRetriever()
    graph_memories_with_scores = graph_retriever.search_relevant_memories(
      query=user_prompt,
      user_id=user_id,
      k=3
    )
    print(f"[GraphDB] Retrieved {len(graph_memories_with_scores)} memories")
    for i, (mem_text, score) in enumerate(graph_memories_with_scores, 1):
      print(f"[GraphDB] Memory G{i} (score={score:.4f}): {mem_text[:80]}...")

    total_memories = len(vector_memories_with_scores) + len(graph_memories_with_scores)
    print(f"[Combined] Total memories: {total_memories} (Vector: {len(vector_memories_with_scores)}, Graph: {len(graph_memories_with_scores)})")

  except Exception as e:
    print(f"[Combined] Memory retrieval failed, continuing without long-term memory: {e}")
    import traceback
    traceback.print_exc()

  # システムプロンプトを生成（短期記憶・長期記憶を埋め込み）
  system_prompt = create_system_prompt(
    short_term_memory_text,
    vector_memories_with_scores,
    graph_memories_with_scores
  )
  print(f"[SystemPrompt] Generated system prompt:\n{system_prompt}")

  # メッセージリストを構築
  messages = [
    SystemMessage(content=system_prompt),
    HumanMessage(content=user_prompt)
  ]
  

  # 過去の履歴を含めて問い合わせ
  full_response = ""
  for chunk in llm.stream(messages):
    full_response += chunk.content
    yield chunk.content

  # ユーザーメッセージとAIの会話をDynamoDBに保存
  # セッションIDに対して1レコードだけ保存される
  # 2つのメッセージを一括で追加することで、DynamoDB書き込みを1回に削減
  # 注意: 元のユーザープロンプト（拡張前）を保存
  memory.add_messages([HumanMessage(content=user_prompt), AIMessage(content=full_response)])

  # セッションメタデータを設定（processed=false, last_updated_at）
  set_session_metadata(user_id, session_id)
