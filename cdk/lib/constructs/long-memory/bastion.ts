import * as ec2 from "aws-cdk-lib/aws-ec2";
import * as iam from "aws-cdk-lib/aws-iam";
import { Construct } from "constructs";

import type { configTypes } from "@/config";

interface BastionProps {
  readonly config: configTypes;
  readonly vpc: ec2.IVpc;
  readonly targetSecurityGroup: ec2.ISecurityGroup;
}

export class Bastion extends Construct {
  public readonly instance: ec2.IInstance;
  public readonly securityGroup: ec2.ISecurityGroup;

  constructor(scope: Construct, id: string, props: BastionProps) {
    super(scope, id);
    const { config, vpc, targetSecurityGroup } = props;

    // Bastionセキュリティグループ
    const bastionSg = new ec2.SecurityGroup(this, "BastionSecurityGroup", {
      vpc,
      description: "Security group for Bastion instance",
      allowAllOutbound: true,
    });

    this.securityGroup = bastionSg;

    // OpenSearchへのアクセスを許可
    targetSecurityGroup.addIngressRule(
      bastionSg,
      ec2.Port.tcp(443),
      "Allow HTTPS from Bastion"
    );

    // SSM用のIAMロール
    const role = new iam.Role(this, "BastionRole", {
      assumedBy: new iam.ServicePrincipal("ec2.amazonaws.com"),
      managedPolicies: [
        // SSM Session Manager用
        iam.ManagedPolicy.fromAwsManagedPolicyName(
          "AmazonSSMManagedInstanceCore"
        ),
      ],
    });

    // Bastionインスタンス作成
    this.instance = new ec2.Instance(this, "BastionInstance", {
      vpc,
      vpcSubnets: {
        subnetType: ec2.SubnetType.PUBLIC,
      },
      instanceType: new ec2.InstanceType(config.bastion.instanceType),
      machineImage: ec2.MachineImage.latestAmazonLinux2023(),
      securityGroup: bastionSg,
      role,

      // SSM Session Manager用の設定
      ssmSessionPermissions: true,
    });
  }
}
