import * as lambda from "aws-cdk-lib/aws-lambda";
import { Platform } from "aws-cdk-lib/aws-ecr-assets";
import * as cloudfront from "aws-cdk-lib/aws-cloudfront";
import * as bedrock from "aws-cdk-lib/aws-bedrock";

import { env } from "./validate-env";

export const config = {
  env: { ...env },
  region: "ap-northeast-1",
  regionUS: "us-east-1",
  prefix: "prod",
  vpc: {
    cidr: "10.0.0.0/16",
    maxAzs: 2,
    internet: true,
    nats: 0,
    subnet: {
      public: "Public",
      private: "Private",
      privateEndpoint: "PrivateEndpoint"
    }
  },
  edgeFunction: {
    cf: {
      codePath: "../../../resources/lambda-function/edge-function",
      handler: "edge-function.handler",
      runtime: lambda.Runtime.NODEJS_22_X,
      memory: 128,
      timeout: 5,
    }
  },
  lambdaFunction: {
   front: {
    codePath: "../../../../frontend/",
    platform: Platform.LINUX_AMD64,
    memory: 1024,
    timeout: 300,
    port: "8080",
   },
   agent: {
    codePath: "../../../../agent/",
    platform: Platform.LINUX_AMD64,
    memory: 1024,
    timeout: 300,
    port: "8080",
    modelId: bedrock.FoundationModelIdentifier.ANTHROPIC_CLAUDE_3_HAIKU_20240307_V1_0.modelId,
   },
   shortMemoryScan: {
    runtime: lambda.Runtime.NODEJS_22_X,
    handler: "handler",
    memory: 512,
    timeout: 300,
    codePath: "../../../resources/lambda-function/short-memory-scan-function/function.js",
   }
  },
  ecs: {
    agent: {
      codePath: "../../../../agent/",
      platform: Platform.LINUX_AMD64,
      cpu: 512,
      memory: 1024,
      port: "8080",
      modelId: bedrock.FoundationModelIdentifier.ANTHROPIC_CLAUDE_3_HAIKU_20240307_V1_0.modelId,
      desiredCount: 1,
    }
  },
  cloudfront: {
    function:  {
      connectionTimeout: 6,
      readTimeout: 60,
      runtime: cloudfront.FunctionRuntime.JS_2_0,
      codePath: "../../../resources/lambda-function/cloudfront-function/function.js" 
    }
  },
  dynamodb: {
    partitionKey: "user_id",
    sortKey: "session_id",
    indexName: "ProcessedIndex",
  },
  sqs: {
    visibilityTimeout: 300,
    retentionPeriod: 4,
  },
  shortMemoryScan: {
    scheduleRateMinutes: 5
  },
  opensearch: {
    domainName: "conversation-memory",
    instanceType: "t3.small.search",
    instanceCount: 1,
    volumeSize: 10,
  },
  bastion: {
    instanceType: "t3.micro",
  },
  bedrock: {
    embeddingModelId: "amazon.titan-embed-text-v2:0",
  },
  neptune: {
    instanceType: "db.t3.medium",
    instanceCount: 1,
  },
};

export type configTypes = typeof config;
