import { Construct } from "constructs";
import * as ec2 from "aws-cdk-lib/aws-ec2";
import * as ecs from "aws-cdk-lib/aws-ecs";
import * as iam from "aws-cdk-lib/aws-iam";
import * as cdk from "aws-cdk-lib";
import * as path from "path";
import * as logs from "aws-cdk-lib/aws-logs";
import type * as sqs from "aws-cdk-lib/aws-sqs";
import type { configTypes } from "@/config";

interface MemoryEcsProps {
  readonly config: configTypes;
  readonly vpc: ec2.IVpc;
  readonly sqsQueue: sqs.IQueue;
  readonly openSearchEndpoint: string;
  readonly openSearchSecurityGroup: ec2.ISecurityGroup;
  readonly neptuneEndpoint: string;
  readonly neptuneSecurityGroup: ec2.ISecurityGroup;
}

export class MemoryEcs extends Construct {
  public readonly service: ecs.IFargateService;

  constructor(scope: Construct, id: string, props: MemoryEcsProps) {
    super(scope, id);
    const { config, vpc, sqsQueue, openSearchEndpoint, openSearchSecurityGroup, neptuneEndpoint, neptuneSecurityGroup } = props;

    // ECS Cluster
    const cluster = new ecs.Cluster(this, "MemoryCluster", {
      vpc: vpc,
    });

    // Task Definition
    const taskDefinition = new ecs.FargateTaskDefinition(this, "MemoryTaskDef", {
      memoryLimitMiB: 1024,
      cpu: 512,
      runtimePlatform: {
        operatingSystemFamily: ecs.OperatingSystemFamily.LINUX,
        cpuArchitecture: ecs.CpuArchitecture.X86_64,
      },
    });

    // CloudWatch Logs
    const logGroup = new logs.LogGroup(this, "MemoryLogGroup", {
      retention: logs.RetentionDays.ONE_WEEK,
      removalPolicy: cdk.RemovalPolicy.DESTROY,
    });

    // Execution Role: CloudWatch Logsへの書き込み権限を付与
    taskDefinition.executionRole?.addManagedPolicy(
      iam.ManagedPolicy.fromAwsManagedPolicyName("service-role/AmazonECSTaskExecutionRolePolicy")
    );

    // Container Definition
    taskDefinition.addContainer("MemoryContainer", {
      image: ecs.ContainerImage.fromAsset(
        path.join(__dirname, "../../../../memory"),
        {
          platform: config.ecs.agent.platform,
        }
      ),
      logging: ecs.LogDrivers.awsLogs({
        streamPrefix: "memory",
        logGroup: logGroup,
      }),
      environment: {
        SQS_QUEUE_URL: sqsQueue.queueUrl,
        OPENSEARCH_HOST: openSearchEndpoint,
        OPENSEARCH_INDEX_NAME: config.opensearch.domainName,
        BEDROCK_EMBEDDING_MODEL_ID: config.bedrock.embeddingModelId,
        NEPTUNE_ENDPOINT: `wss://${neptuneEndpoint}:8182/gremlin`,
      },
    });

    // Task Role: Bedrock APIアクセス権限を付与
    taskDefinition.taskRole.addManagedPolicy(
      iam.ManagedPolicy.fromAwsManagedPolicyName("AmazonBedrockFullAccess")
    );

    // Task Role: SQSキューへのアクセス権限を付与
    sqsQueue.grantConsumeMessages(taskDefinition.taskRole);

    // Security Group for ECS Service
    const ecsSecurityGroup = new ec2.SecurityGroup(this, "MemoryEcsSG", {
      vpc: vpc,
      description: "Security group for Memory ECS Service",
      allowAllOutbound: false,
    });

    // VPC内部へのアウトバウンド通信を許可
    ecsSecurityGroup.addEgressRule(
      ec2.Peer.ipv4(vpc.vpcCidrBlock),
      ec2.Port.allTraffic(),
      "Allow outbound within VPC"
    );

    // HTTPS通信を許可（Bedrock API用）
    ecsSecurityGroup.addEgressRule(
      ec2.Peer.anyIpv4(),
      ec2.Port.tcp(443),
      "Allow HTTPS outbound for Bedrock API"
    );

    // OpenSearchへのアクセスを許可
    openSearchSecurityGroup.addIngressRule(
      ecsSecurityGroup,
      ec2.Port.tcp(443),
      "Allow HTTPS from Memory ECS"
    );

    // Neptuneへのアクセスを許可
    neptuneSecurityGroup.addIngressRule(
      ecsSecurityGroup,
      ec2.Port.tcp(8182),
      "Allow Gremlin from Memory ECS"
    );

    // ECS Service
    const service = new ecs.FargateService(this, "MemoryService", {
      cluster: cluster,
      taskDefinition: taskDefinition,
      desiredCount: 1,
      vpcSubnets: vpc.selectSubnets({
        subnetGroupName: config.vpc.subnet.private,
      }),
      securityGroups: [ecsSecurityGroup],
      assignPublicIp: false,
    });

    this.service = service;
  }
}
