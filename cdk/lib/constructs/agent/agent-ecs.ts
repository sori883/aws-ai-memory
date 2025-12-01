import { Construct } from "constructs";
import * as ec2 from "aws-cdk-lib/aws-ec2";
import * as ecs from "aws-cdk-lib/aws-ecs";
import * as elbv2 from "aws-cdk-lib/aws-elasticloadbalancingv2";
import * as iam from "aws-cdk-lib/aws-iam";
import * as cdk from "aws-cdk-lib";
import * as path from "path";
import * as logs from "aws-cdk-lib/aws-logs";
import type { configTypes } from "@/config";
import type * as dynamodb from "aws-cdk-lib/aws-dynamodb";

interface AgentEcsProps {
  readonly config: configTypes;
  readonly vpc: ec2.IVpc;
  readonly dynamodb: dynamodb.ITable;
  readonly openSearchEndpoint: string;
  readonly openSearchSecurityGroup: ec2.ISecurityGroup;
  readonly neptuneEndpoint: string;
  readonly neptuneSecurityGroup: ec2.ISecurityGroup;
}

export class AgentEcs extends Construct {
  public readonly service: ecs.IFargateService;
  public readonly loadBalancer: elbv2.IApplicationLoadBalancer;
  public readonly serviceUrl: string;

  constructor(scope: Construct, id: string, props: AgentEcsProps) {
    super(scope, id);
    const { config, vpc, dynamodb, openSearchEndpoint, openSearchSecurityGroup, neptuneEndpoint, neptuneSecurityGroup } = props;

    // ECS Cluster
    const cluster = new ecs.Cluster(this, "AgentCluster", {
      vpc: vpc,
    });

    // Task Definition
    const taskDefinition = new ecs.FargateTaskDefinition(this, "AgentTaskDef", {
      memoryLimitMiB: config.ecs.agent.memory,
      cpu: config.ecs.agent.cpu,
      runtimePlatform: {
        operatingSystemFamily: ecs.OperatingSystemFamily.LINUX,
        cpuArchitecture: ecs.CpuArchitecture.X86_64,
      },
    });

    // CloudWatch Logs
    const logGroup = new logs.LogGroup(this, "AgentLogGroup", {
      retention: logs.RetentionDays.ONE_WEEK,
      removalPolicy: cdk.RemovalPolicy.DESTROY,
    });

    // Container Definition
    taskDefinition.addContainer("AgentContainer", {
      image: ecs.ContainerImage.fromAsset(
        path.join(__dirname, config.ecs.agent.codePath),
        {
          platform: config.ecs.agent.platform,
        }
      ),
      logging: ecs.LogDrivers.awsLogs({
        streamPrefix: "agent",
        logGroup: logGroup,
      }),
      environment: {
        PORT: config.ecs.agent.port,
        MODEL_ID: config.ecs.agent.modelId,
        DYNAMODB_TABLE_NAME: dynamodb.tableName,
        OPENSEARCH_HOST: openSearchEndpoint,
        OPENSEARCH_INDEX_NAME: config.opensearch.domainName,
        BEDROCK_EMBEDDING_MODEL_ID: config.bedrock.embeddingModelId,
        NEPTUNE_ENDPOINT: neptuneEndpoint,
      },
      portMappings: [
        {
          containerPort: parseInt(config.ecs.agent.port),
          protocol: ecs.Protocol.TCP,
        },
      ],
      healthCheck: {
        command: ["CMD-SHELL", `python -c "import urllib.request; urllib.request.urlopen('http://localhost:${config.ecs.agent.port}/health')" || exit 1`],
        interval: cdk.Duration.seconds(30),
        timeout: cdk.Duration.seconds(5),
        retries: 3,
        startPeriod: cdk.Duration.seconds(60),
      },
    });

    // Task Role: Bedrock APIアクセス権限を付与
    taskDefinition.taskRole.addManagedPolicy(
      iam.ManagedPolicy.fromAwsManagedPolicyName("AmazonBedrockFullAccess")
    );

    // Task Role: DynamoDBテーブルへのアクセス権限を付与
    dynamodb.grantReadWriteData(taskDefinition.taskRole);

    // Security Group for ECS Service
    const ecsSecurityGroup = new ec2.SecurityGroup(this, "AgentEcsSG", {
      vpc: vpc,
      description: "Security group for Agent ECS Service",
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
      "Allow HTTPS from Agent ECS"
    );

    // Neptuneへのアクセスを許可
    neptuneSecurityGroup.addIngressRule(
      ecsSecurityGroup,
      ec2.Port.tcp(8182),
      "Allow Gremlin from Agent ECS"
    );

    // Application Load Balancer
    const alb = new elbv2.ApplicationLoadBalancer(this, "AgentALB", {
      vpc: vpc,
      internetFacing: false,
      vpcSubnets: vpc.selectSubnets({
        subnetGroupName: config.vpc.subnet.private,
      }),
    });

    this.loadBalancer = alb;

    // Security Group for ALB
    const albSecurityGroup = new ec2.SecurityGroup(this, "AgentAlbSG", {
      vpc: vpc,
      description: "Security group for Agent ALB",
      allowAllOutbound: false,
    });

    // ALBからECSへの通信を許可
    albSecurityGroup.addEgressRule(
      ecsSecurityGroup,
      ec2.Port.tcp(parseInt(config.ecs.agent.port)),
      "Allow ALB to ECS"
    );

    // ECSがALBからの通信を受け入れる
    ecsSecurityGroup.addIngressRule(
      albSecurityGroup,
      ec2.Port.tcp(parseInt(config.ecs.agent.port)),
      "Allow from ALB"
    );

    // VPC内からALBへのアクセスを許可
    albSecurityGroup.addIngressRule(
      ec2.Peer.ipv4(vpc.vpcCidrBlock),
      ec2.Port.tcp(80),
      "Allow HTTP from VPC"
    );

    alb.addSecurityGroup(albSecurityGroup);

    // Target Group
    const targetGroup = new elbv2.ApplicationTargetGroup(this, "AgentTargetGroup", {
      vpc: vpc,
      port: parseInt(config.ecs.agent.port),
      protocol: elbv2.ApplicationProtocol.HTTP,
      targetType: elbv2.TargetType.IP,
      healthCheck: {
        path: "/health",
        interval: cdk.Duration.seconds(30),
        timeout: cdk.Duration.seconds(5),
        healthyThresholdCount: 2,
        unhealthyThresholdCount: 3,
      },
      deregistrationDelay: cdk.Duration.seconds(30),
    });

    // Listener
    alb.addListener("AgentListener", {
      port: 80,
      protocol: elbv2.ApplicationProtocol.HTTP,
      defaultTargetGroups: [targetGroup],
    });

    // ECS Service
    const service = new ecs.FargateService(this, "AgentService", {
      cluster: cluster,
      taskDefinition: taskDefinition,
      desiredCount: config.ecs.agent.desiredCount,
      vpcSubnets: vpc.selectSubnets({
        subnetGroupName: config.vpc.subnet.private,
      }),
      securityGroups: [ecsSecurityGroup],
      assignPublicIp: false,
      healthCheckGracePeriod: cdk.Duration.seconds(60),
    });

    // Attach to Target Group
    service.attachToApplicationTargetGroup(targetGroup);

    this.service = service;

    // Service URL
    this.serviceUrl = `http://${alb.loadBalancerDnsName}`;
  }
}
