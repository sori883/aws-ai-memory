import type { configTypes } from "@/config";
import * as ec2 from "aws-cdk-lib/aws-ec2";
import { Construct } from "constructs";

interface VpcEndpointProps {
  readonly vpc: ec2.IVpc;
  readonly config: configTypes["vpc"];
}

export class VpcEndpoint extends Construct {
  constructor(scope: Construct, id: string, props: VpcEndpointProps) {
    super(scope, id);
    const { config, vpc } = props;

    // VPCエンドポイント用のセキュリティグループ
    const vpcEndpointSecurityGroup = new ec2.SecurityGroup(
      this,
      "VpcEndpointSG",
      {
        vpc: vpc,
        description: "Security group for VPC Endpoints",
        allowAllOutbound: true,
      }
    );

    // VPC内部からのHTTPS通信を許可
    vpcEndpointSecurityGroup.addIngressRule(
      ec2.Peer.ipv4(vpc.vpcCidrBlock),
      ec2.Port.tcp(443),
      "Allow HTTPS from VPC"
    );

    vpc.addInterfaceEndpoint("EcrApiEndpoint", {
      service: ec2.InterfaceVpcEndpointAwsService.ECR,
      privateDnsEnabled: true,
      securityGroups: [vpcEndpointSecurityGroup],
      subnets: {
        subnetGroupName: config.subnet.privateEndpoint,
      },
    });

    vpc.addInterfaceEndpoint("EcrDkrEndpoint", {
      service: ec2.InterfaceVpcEndpointAwsService.ECR_DOCKER,
      privateDnsEnabled: true,
      securityGroups: [vpcEndpointSecurityGroup],
      subnets: {
        subnetGroupName: config.subnet.privateEndpoint,
      },
    });

    vpc.addInterfaceEndpoint("BedrockRuntimeEndpoint", {
      service: ec2.InterfaceVpcEndpointAwsService.BEDROCK_RUNTIME,
      privateDnsEnabled: true,
      securityGroups: [vpcEndpointSecurityGroup],
      subnets: {
        subnetGroupName: config.subnet.privateEndpoint,
      },
    });

    vpc.addInterfaceEndpoint("LogsEndpoint", {
      service: ec2.InterfaceVpcEndpointAwsService.CLOUDWATCH_LOGS,
      privateDnsEnabled: true,
      securityGroups: [vpcEndpointSecurityGroup],
      subnets: {
        subnetGroupName: config.subnet.privateEndpoint,
      },
    });

    vpc.addInterfaceEndpoint("LambdaEndpoint", {
      service: ec2.InterfaceVpcEndpointAwsService.LAMBDA,
      privateDnsEnabled: true,
      securityGroups: [vpcEndpointSecurityGroup],
      subnets: {
        subnetGroupName: config.subnet.privateEndpoint,
      },
    });

    vpc.addInterfaceEndpoint("SqsEndpoint", {
      service: ec2.InterfaceVpcEndpointAwsService.SQS,
      privateDnsEnabled: true,
      securityGroups: [vpcEndpointSecurityGroup],
      subnets: {
        subnetGroupName: config.subnet.privateEndpoint,
      },
    });

    vpc.addGatewayEndpoint("DynamoDBEndpoint", {
      service: ec2.GatewayVpcEndpointAwsService.DYNAMODB,
      subnets: [
        {
          subnetGroupName: config.subnet.private,
        },
        {
          subnetGroupName: config.subnet.privateEndpoint,
        },
      ],
    });

    vpc.addGatewayEndpoint("S3GatewayEndpoint", {
      service: ec2.GatewayVpcEndpointAwsService.S3,
      subnets: [
        {
          subnetGroupName: config.subnet.private,
        },
        {
          subnetGroupName: config.subnet.privateEndpoint,
        },
      ],
    });
  }
}
