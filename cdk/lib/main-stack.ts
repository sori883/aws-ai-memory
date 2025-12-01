import type { StackProps } from "aws-cdk-lib";
import type { Construct } from "constructs";
import type * as lambda from "aws-cdk-lib/aws-lambda";
import { Stack } from "aws-cdk-lib";
import * as ec2 from "aws-cdk-lib/aws-ec2";

import type { configTypes } from "@/config";
import { Vpc } from "./constructs/network/vpc";
import { VpcEndpoint } from "./constructs/network/vpc-endpoint";
import { FrontendLambda } from "./constructs/frontend/frontend-lambda";
import { CloudFrontDistribution } from "./constructs/frontend/cloudfront";
import { AgentEcs } from "./constructs/agent/agent-ecs";
import { ShortMemoryDynamo } from "./constructs/short-memory/dynamo";
import { ShortMemorySqs } from "./constructs/short-memory/sqs";
import { ShortMemoryScan } from "./constructs/short-memory/short-memory-scan";
import { MemoryEcs } from "./constructs/long-memory/memory-ecs";
import { OpenSearch } from "./constructs/long-memory/opensearch";
import { Bastion } from "./constructs/long-memory/bastion";
import { Neptune } from "./constructs/long-memory/neptune";

interface MainStackProps extends StackProps {
  readonly config: configTypes;
  readonly edgeFunctionVersion: lambda.IVersion;
}

export class MainStack extends Stack {
  constructor(scope: Construct, id: string, props: MainStackProps) {
    super(scope, id, props);
    const { config, edgeFunctionVersion } = props;

    const vpc = new Vpc(this, "VPC", { config });

    new VpcEndpoint(this, "VpcEndpoint", {
      config: config.vpc,
      vpc: vpc.defaultVpc,
    });

    const shortMemory = new ShortMemoryDynamo(this, "ShortMemoryDynamo", {
      config: config,
    });

    const shortMemorySqs = new ShortMemorySqs(this, "ShortMemorySqs", {
      config: config,
    });

    new ShortMemoryScan(this, "ShortMemoryScan", {
      dynamodbTable: shortMemory.dynamodbTable,
      sqsQueue: shortMemorySqs.queue,
      config: config,
    });

    // OpenSearchセキュリティグループ
    const openSearchSg = new ec2.SecurityGroup(this, "OpenSearchSecurityGroup", {
      vpc: vpc.defaultVpc,
      description: "Security group for OpenSearch",
      allowAllOutbound: true,
    });

    // Neptuneセキュリティグループ
    const neptuneSg = new ec2.SecurityGroup(this, "NeptuneSecurityGroup", {
      vpc: vpc.defaultVpc,
      description: "Security group for Neptune",
      allowAllOutbound: true,
    });

    // OpenSearchドメイン
    const openSearch = new OpenSearch(this, "OpenSearch", {
      config: config,
      vpc: vpc.defaultVpc,
      securityGroup: openSearchSg,
    });

    // Neptuneクラスター
    const neptune = new Neptune(this, "Neptune", {
      config: config,
      vpc: vpc.defaultVpc,
      securityGroup: neptuneSg,
    });

    // Bastionインスタンス（OpenSearchとNeptune両方にアクセス）
    const bastion = new Bastion(this, "Bastion", {
      config: config,
      vpc: vpc.defaultVpc,
      targetSecurityGroup: openSearchSg,
    });

    // BastionからNeptuneへのアクセスを許可
    neptuneSg.addIngressRule(
      bastion.securityGroup,
      ec2.Port.tcp(8182),
      "Allow Gremlin from Bastion"
    );

    new MemoryEcs(this, "MemoryEcs", {
      config: config,
      vpc: vpc.defaultVpc,
      sqsQueue: shortMemorySqs.queue,
      openSearchEndpoint: openSearch.openSearchEndpoint,
      openSearchSecurityGroup: openSearchSg,
      neptuneEndpoint: neptune.endpoint,
      neptuneSecurityGroup: neptuneSg,
    });

    const agentEcs = new AgentEcs(this, "AgentEcs", {
      config: config,
      vpc: vpc.defaultVpc,
      dynamodb: shortMemory.dynamodbTable,
      openSearchEndpoint: openSearch.openSearchEndpoint,
      openSearchSecurityGroup: openSearchSg,
      neptuneEndpoint: neptune.endpoint,
      neptuneSecurityGroup: neptuneSg,
    });

    const frontLambda = new FrontendLambda(this, "FrontendLambda", {
      config: config,
      vpc: vpc.defaultVpc,
      backendServiceUrl: agentEcs.serviceUrl,
    });

    new CloudFrontDistribution(this, "CloudFront", {
      config: config.cloudfront,
      functionUrl: frontLambda.functionUrl,
      edgeFunctionVersion: edgeFunctionVersion,
    });
  }
}
