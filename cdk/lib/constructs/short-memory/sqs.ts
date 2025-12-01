import * as cdk from "aws-cdk-lib";
import * as constructs from "constructs";
import * as sqs from "aws-cdk-lib/aws-sqs";
import type { configTypes } from "@/config";

interface ShortMemorySqsProps {
  readonly config: configTypes;
}

export class ShortMemorySqs extends constructs.Construct {
  public readonly queue: sqs.Queue;

  constructor(scope: constructs.Construct, id: string, props: ShortMemorySqsProps) {
    super(scope, id);
    const { config } = props;

    // SQSキュー（シンプル構成）
    this.queue = new sqs.Queue(this, "ShortMemoryQueue", {
      visibilityTimeout: cdk.Duration.seconds(config.sqs.visibilityTimeout),
      retentionPeriod: cdk.Duration.days(config.sqs.retentionPeriod),
      removalPolicy: cdk.RemovalPolicy.DESTROY,
    });
  }
}
