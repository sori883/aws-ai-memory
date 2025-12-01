import * as cdk from "aws-cdk-lib";
import * as constructs from "constructs";
import * as dynamodb from "aws-cdk-lib/aws-dynamodb";
import type { configTypes } from "@/config";

interface ShortMemoryDynamoProps {
  readonly config: configTypes;
}

export class ShortMemoryDynamo extends constructs.Construct {
  public readonly dynamodbTable: dynamodb.ITable;

  constructor(scope: constructs.Construct, id: string, props: ShortMemoryDynamoProps) {
    super(scope, id);
    const { config } = props;

    const table = new dynamodb.Table(this, "ChatHistory", {
      partitionKey: {
        name: config.dynamodb.partitionKey,
        type: dynamodb.AttributeType.STRING,
      },
      sortKey: {
        name: config.dynamodb.sortKey,
        type: dynamodb.AttributeType.STRING,
      },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      pointInTimeRecovery: true,
      removalPolicy: cdk.RemovalPolicy.DESTROY,
    });

    // GSI for querying unprocessed sessions efficiently
    table.addGlobalSecondaryIndex({
      indexName: config.dynamodb.indexName,
      partitionKey: {
        name: "processed",
        type: dynamodb.AttributeType.STRING,
      },
      sortKey: {
        name: "last_updated_at",
        type: dynamodb.AttributeType.STRING,
      },
      projectionType: dynamodb.ProjectionType.ALL,
    });

    this.dynamodbTable = table;
  }
}