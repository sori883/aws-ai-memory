import * as ec2 from "aws-cdk-lib/aws-ec2";
import { Construct } from "constructs";

import type { configTypes } from "@/config";

interface VpcProps {
  readonly config: configTypes;
}

export class Vpc extends Construct {
  public readonly defaultVpc: ec2.IVpc;

  // VPC作成
  constructor(scope: Construct, id: string, props: VpcProps) {
    super(scope, id);
    const { config } = props;

    this.defaultVpc = new ec2.Vpc(this, "DefaultVpc", {
      ipAddresses: ec2.IpAddresses.cidr(config.vpc.cidr),
      maxAzs: config.vpc.maxAzs,
      createInternetGateway: config.vpc.internet,
      natGateways: config.vpc.internet ? config.vpc.nats : 0,
      ...(config.vpc.internet &&
        config.vpc.nats > 0 && {
          natGatewaySubnets: {
            subnetType: ec2.SubnetType.PUBLIC,
            subnetGroupName: "Public",
          },
        }),
      subnetConfiguration:
        config.vpc.internet && config.vpc.nats > 0
          ? [
              {
                cidrMask: 24,
                name: config.vpc.subnet.public,
                subnetType: ec2.SubnetType.PUBLIC,
              },
              {
                cidrMask: 24,
                name: config.vpc.subnet.private,
                subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS,
              },
              {
                cidrMask: 24,
                name: config.vpc.subnet.privateEndpoint,
                subnetType: ec2.SubnetType.PRIVATE_ISOLATED,
              },
            ]
          : [
              {
                cidrMask: 24,
                name: config.vpc.subnet.public,
                subnetType: ec2.SubnetType.PUBLIC,
              },
              {
                cidrMask: 24,
                name: config.vpc.subnet.private,
                subnetType: ec2.SubnetType.PRIVATE_ISOLATED,
              },
              {
                cidrMask: 24,
                name: config.vpc.subnet.privateEndpoint,
                subnetType: ec2.SubnetType.PRIVATE_ISOLATED,
              },
            ],
    });
  }
}
