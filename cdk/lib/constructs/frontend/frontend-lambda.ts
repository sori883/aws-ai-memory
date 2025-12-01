import { Construct } from "constructs";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as ec2 from "aws-cdk-lib/aws-ec2";
import * as iam from "aws-cdk-lib/aws-iam";
import * as cdk from "aws-cdk-lib";
import * as path from "path";
import type { configTypes } from "@/config";

interface FunctionProps {
  readonly config: configTypes;
  readonly vpc: ec2.IVpc;
  readonly backendServiceUrl: string;
}

export class FrontendLambda extends Construct {
  public readonly function: lambda.DockerImageFunction;
  public readonly functionUrl: lambda.IFunctionUrl;

  constructor(scope: Construct, id: string, props: FunctionProps) {
    super(scope, id);
    const { config, vpc, backendServiceUrl } = props;

    // セキュリティグループ
    const securityGroup = new ec2.SecurityGroup(this, "FrontendLambdaSG", {
      vpc: vpc,
      description: "Security group for Frontend Lambda",
      allowAllOutbound: false,
    });

    // VPC内部へのアウトバウンド通信を許可
    securityGroup.addEgressRule(
      ec2.Peer.ipv4(vpc.vpcCidrBlock),
      ec2.Port.allTraffic(),
    );

    this.function = new lambda.DockerImageFunction(this, "Frontendfunction", {
      code: lambda.DockerImageCode.fromImageAsset(path.join(__dirname, config.lambdaFunction.front.codePath), {
        platform: config.lambdaFunction.front.platform,
      }),
      timeout: cdk.Duration.seconds(config.lambdaFunction.front.timeout),
      memorySize: config.lambdaFunction.front.memory,
      vpc: vpc,
      vpcSubnets: {
        subnetGroupName: "Private",
      },
      securityGroups: [securityGroup],
      environment: {
        AWS_LWA_INVOKE_MODE: "response_stream",
        PORT: config.lambdaFunction.front.port,
        BACKEND_URL: `${backendServiceUrl}/events`,
      },
    });

    // AmazonBedrockFullAccess マネージドポリシーを付与
    this.function.role?.addManagedPolicy(
      iam.ManagedPolicy.fromAwsManagedPolicyName("AmazonBedrockFullAccess")
    );

    // BedrockAgentCoreFullAccess マネージドポリシーを付与
    this.function.role?.addManagedPolicy(
      iam.ManagedPolicy.fromAwsManagedPolicyName("BedrockAgentCoreFullAccess")
    );

    // AWSLambdaInvocation-DynamoDB マネージドポリシーを付与
    this.function.role?.addManagedPolicy(
      iam.ManagedPolicy.fromAwsManagedPolicyName("AWSLambdaInvocation-DynamoDB")
    );

    // 関数URLでアクセスする
    this.functionUrl = this.function.addFunctionUrl({
      authType: lambda.FunctionUrlAuthType.AWS_IAM,
      invokeMode: lambda.InvokeMode.RESPONSE_STREAM,
    });
  }
}