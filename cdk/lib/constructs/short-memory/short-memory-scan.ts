import * as cdk from "aws-cdk-lib";
import * as constructs from "constructs";
import type * as lambda from "aws-cdk-lib/aws-lambda";
import { NodejsFunction } from "aws-cdk-lib/aws-lambda-nodejs";
import * as events from "aws-cdk-lib/aws-events";
import * as targets from "aws-cdk-lib/aws-events-targets";
import type * as dynamodb from "aws-cdk-lib/aws-dynamodb";
import type * as sqs from "aws-cdk-lib/aws-sqs";
import * as path from "path";
import type { configTypes } from "@/config";

interface ShortMemoryScanProps {
  readonly dynamodbTable: dynamodb.ITable;
  readonly sqsQueue: sqs.IQueue;
  readonly config: configTypes;
}

export class ShortMemoryScan extends constructs.Construct {
  public readonly scannerFunction: lambda.IFunction;

  constructor(scope: constructs.Construct, id: string, props: ShortMemoryScanProps) {
    super(scope, id);
    const { dynamodbTable, sqsQueue, config } = props;

    // Lambda関数を作成
    this.scannerFunction = new NodejsFunction(this, "ShortMemoryScanFunction", {
      entry: path.join(__dirname, config.lambdaFunction.shortMemoryScan.codePath),
      handler: config.lambdaFunction.shortMemoryScan.handler,
      runtime: config.lambdaFunction.shortMemoryScan.runtime,
      timeout: cdk.Duration.seconds(config.lambdaFunction.shortMemoryScan.timeout),
      memorySize: config.lambdaFunction.shortMemoryScan.memory,
      environment: {
        DYNAMODB_TABLE_NAME: dynamodbTable.tableName,
        SQS_QUEUE_URL: sqsQueue.queueUrl,
        DYNAMODB_INDEX_NAME: config.dynamodb.indexName,
      },
      bundling: {
        externalModules: [],
        nodeModules: [
          "@aws-sdk/client-dynamodb",
          "@aws-sdk/util-dynamodb",
          "@aws-sdk/client-sqs"
        ],
      },
    });

    // Lambda関数にDynamoDBとSQSの権限を付与
    dynamodbTable.grantReadWriteData(this.scannerFunction);
    sqsQueue.grantSendMessages(this.scannerFunction);

    // EventBridge Ruleを作成（10分毎に実行）
    const rule = new events.Rule(this, "ShortMemoryScanRule", {
      schedule: events.Schedule.rate(cdk.Duration.minutes(config.shortMemoryScan.scheduleRateMinutes)),
      description: "Trigger short memory scan every 10 minutes to check for inactive sessions",
    });

    // Lambdaをターゲットに追加
    rule.addTarget(new targets.LambdaFunction(this.scannerFunction, {
      retryAttempts: 2,
    }));
  }
}
