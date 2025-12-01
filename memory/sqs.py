"""SQSポーリングエントリーポイント"""
import os
import sys
import boto3
from main import process_message


def main() -> None:
    """
    SQSをロングポーリングしてメッセージを処理する

    環境変数:
        SQS_QUEUE_URL: SQSキューのURL
        AWS_DEFAULT_REGION: AWSリージョン (デフォルト: ap-northeast-1)
    """
    print("=" * 60, flush=True)
    print("Memory ECS Container Started!", flush=True)
    print("=" * 60, flush=True)

    queue_url = os.environ.get("SQS_QUEUE_URL")
    region = os.environ.get("AWS_DEFAULT_REGION", "ap-northeast-1")

    print(f"Environment variables:", flush=True)
    print(f"  SQS_QUEUE_URL: {queue_url}", flush=True)
    print(f"  AWS_DEFAULT_REGION: {region}", flush=True)
    print(f"  OPENSEARCH_HOST: {os.environ.get('OPENSEARCH_HOST', 'NOT SET')}", flush=True)
    print(f"  OPENSEARCH_INDEX_NAME: {os.environ.get('OPENSEARCH_INDEX_NAME', 'NOT SET')}", flush=True)
    print(f"  BEDROCK_EMBEDDING_MODEL_ID: {os.environ.get('BEDROCK_EMBEDDING_MODEL_ID', 'NOT SET')}", flush=True)

    if not queue_url:
        print("ERROR: 環境変数 SQS_QUEUE_URL が設定されていません", flush=True)
        sys.exit(1)

    print(f"\nSQSポーリングモードで起動しました", flush=True)
    print(f"キューURL: {queue_url}", flush=True)
    print(f"リージョン: {region}", flush=True)
    print("メッセージを待機中...\n", flush=True)

    # SQSクライアント作成
    sqs = boto3.client("sqs", region_name=region)

    # ロングポーリングでメッセージを受信
    while True:
        try:
            response = sqs.receive_message(
                QueueUrl=queue_url,
                MaxNumberOfMessages=1,  # ほとんど来ない想定なので1件ずつ
                WaitTimeSeconds=20,  # ロングポーリング（最大20秒）
                AttributeNames=["All"],
                MessageAttributeNames=["All"],
            )

            messages = response.get("Messages", [])

            if not messages:
                continue

            print(f"メッセージ受信: {len(messages)}件", flush=True)
            for message in messages:
                print(f"処理開始 - MessageId: {message.get('MessageId')}", flush=True)
                # メッセージを処理
                process_message({
                    "MessageId": message.get("MessageId"),
                    "Body": message.get("Body"),
                    "Attributes": message.get("Attributes", {}),
                    "MessageAttributes": message.get("MessageAttributes", {}),
                })

                # メッセージを削除
                sqs.delete_message(
                    QueueUrl=queue_url,
                    ReceiptHandle=message["ReceiptHandle"]
                )
                print("メッセージを削除しました\n", flush=True)

        except KeyboardInterrupt:
            print("\n終了します", flush=True)
            break
        except Exception as e:
            print(f"ERROR: {type(e).__name__}: {e}", flush=True)
            import traceback
            traceback.print_exc()
            break


if __name__ == "__main__":
    main()
