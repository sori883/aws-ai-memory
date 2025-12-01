const { DynamoDBClient, QueryCommand, UpdateItemCommand } = require("@aws-sdk/client-dynamodb");
const { SQSClient, SendMessageBatchCommand } = require("@aws-sdk/client-sqs");
const { unmarshall } = require("@aws-sdk/util-dynamodb");

const dynamoClient = new DynamoDBClient({ region: process.env.AWS_REGION });
const sqsClient = new SQSClient({ region: process.env.AWS_REGION });

const TABLE_NAME = process.env.DYNAMODB_TABLE_NAME;
const QUEUE_URL = process.env.SQS_QUEUE_URL;
const INDEX_NAME = process.env.DYNAMODB_INDEX_NAME;

// バッチサイズの定数
const SQS_BATCH_SIZE = 10; // SQS SendMessageBatchの最大サイズ

/**
 * EventBridge Schedulerから定期的に実行されるLambda関数
 * DynamoDBをクエリして、未処理（processed=false）のセッションをSQSに送信
 */
exports.handler = async (event) => {
  console.log("Session scanner started", { event });

  if (!TABLE_NAME || !QUEUE_URL || !INDEX_NAME) {
    throw new Error("Required environment variables are not set");
  }

  console.log(`Querying for all unprocessed sessions`);

  try {
    // GSIを使用して未処理のセッションを効率的にクエリ（ページネーション対応）
    const sessions = [];
    let lastEvaluatedKey = undefined;

    do {
      const queryParams = {
        TableName: TABLE_NAME,
        IndexName: INDEX_NAME,
        KeyConditionExpression: "#processed = :false",
        ExpressionAttributeNames: {
          "#processed": "processed"
        },
        ExpressionAttributeValues: {
          ":false": { S: "false" }
        },
        ExclusiveStartKey: lastEvaluatedKey
      };

      const queryResult = await dynamoClient.send(new QueryCommand(queryParams));

      if (queryResult.Items && queryResult.Items.length > 0) {
        sessions.push(...queryResult.Items.map(item => unmarshall(item)));
      }

      lastEvaluatedKey = queryResult.LastEvaluatedKey;
    } while (lastEvaluatedKey);

    console.log(`Found ${sessions.length} unprocessed sessions`);

    if (sessions.length === 0) {
      return {
        statusCode: 200,
        body: JSON.stringify({ message: "No sessions to process" })
      };
    }

    const results = [];

    // SQSバッチ送信
    for (let i = 0; i < sessions.length; i += SQS_BATCH_SIZE) {
      const batch = sessions.slice(i, i + SQS_BATCH_SIZE);

      const entries = batch.map((session, index) => ({
        Id: `${i + index}`,
        MessageBody: JSON.stringify({
          user_id: session.user_id,
          session_id: session.session_id,
          History: session.History,
          last_updated_at: session.last_updated_at,
          event_type: "session_complete"
        }),
        MessageAttributes: {
          event_type: {
            DataType: 'String',
            StringValue: 'session_complete',
          },
          session_id: {
            DataType: 'String',
            StringValue: session.session_id,
          },
          user_id: {
            DataType: 'String',
            StringValue: session.user_id,
          }
        },
      }));

      try {
        const sqsResponse = await sqsClient.send(new SendMessageBatchCommand({
          QueueUrl: QUEUE_URL,
          Entries: entries
        }));

        const successCount = sqsResponse.Successful?.length || 0;
        const failedCount = sqsResponse.Failed?.length || 0;
        console.log(`SQS batch ${i / SQS_BATCH_SIZE + 1}: ${successCount} successful, ${failedCount} failed`);

        if (sqsResponse.Failed && sqsResponse.Failed.length > 0) {
          console.error('Failed SQS messages:', JSON.stringify(sqsResponse.Failed));
        }
      } catch (error) {
        console.error(`Error sending batch to SQS:`, error);
      }
    }

    // DynamoDB更新（UpdateItemで既存データを保持）
    for (const session of sessions) {
      try {
        await dynamoClient.send(new UpdateItemCommand({
          TableName: TABLE_NAME,
          Key: {
            user_id: { S: session.user_id },
            session_id: { S: session.session_id }
          },
          UpdateExpression: "SET #processed = :true",
          ExpressionAttributeNames: {
            "#processed": "processed"
          },
          ExpressionAttributeValues: {
            ":true": { S: "true" }
          }
        }));

        results.push({
          session_id: session.session_id,
          status: 'success'
        });
      } catch (error) {
        console.error(`Error updating session ${session.session_id}:`, error);
        results.push({
          session_id: session.session_id,
          status: 'failed',
          error: error.message
        });
      }
    }

    return {
      statusCode: 200,
      body: JSON.stringify({
        message: 'Session scan completed',
        sessionsProcessed: results.length,
        successCount: results.filter(r => r.status === 'success').length,
        failedCount: results.filter(r => r.status === 'failed').length,
        results: results
      })
    };

  } catch (error) {
    console.error("Error in session scanner:", error);
    throw error;
  }
};

