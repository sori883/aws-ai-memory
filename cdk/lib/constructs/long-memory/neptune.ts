import * as neptune from "aws-cdk-lib/aws-neptune";
import * as ec2 from "aws-cdk-lib/aws-ec2";
import { Construct } from "constructs";

import type { configTypes } from "@/config";

interface NeptuneProps {
  readonly config: configTypes;
  readonly vpc: ec2.IVpc;
  readonly securityGroup: ec2.ISecurityGroup;
}

export class Neptune extends Construct {
  public readonly cluster: neptune.CfnDBCluster;
  public readonly endpoint: string;

  constructor(scope: Construct, id: string, props: NeptuneProps) {
    super(scope, id);
    const { config, vpc, securityGroup } = props;

    // Neptuneサブネットグループ
    const subnetGroup = new neptune.CfnDBSubnetGroup(this, "SubnetGroup", {
      dbSubnetGroupDescription: "Subnet group for Neptune cluster",
      subnetIds: vpc.selectSubnets({
        subnetType: ec2.SubnetType.PRIVATE_ISOLATED,
      }).subnetIds,
    });

    // Neptuneクラスターパラメータグループ
    const clusterParameterGroup = new neptune.CfnDBClusterParameterGroup(
      this,
      "ClusterParameterGroup",
      {
        family: "neptune1.3",
        description: "Parameter group for Neptune cluster",
        parameters: {
          neptune_enable_audit_log: "0",
        },
      }
    );

    // Neptuneパラメータグループ
    const parameterGroup = new neptune.CfnDBParameterGroup(
      this,
      "ParameterGroup",
      {
        family: "neptune1.3",
        description: "Parameter group for Neptune instances",
        parameters: {},
      }
    );

    // Neptuneクラスター作成
    const cluster = new neptune.CfnDBCluster(this, "Cluster", {
      dbSubnetGroupName: subnetGroup.ref,
      vpcSecurityGroupIds: [securityGroup.securityGroupId],
      dbClusterParameterGroupName: clusterParameterGroup.ref,
      engineVersion: "1.3.1.0",
      iamAuthEnabled: false,
      storageEncrypted: true,
      // 試験用なので削除時にスナップショットを作成しない
      deletionProtection: false,
    });

    cluster.addDependency(subnetGroup);
    cluster.addDependency(clusterParameterGroup);

    // Neptuneインスタンス作成
    const instance = new neptune.CfnDBInstance(this, "Instance", {
      dbClusterIdentifier: cluster.ref,
      dbInstanceClass: config.neptune.instanceType,
      dbParameterGroupName: parameterGroup.ref,
    });

    instance.addDependency(cluster);

    // エンドポイント設定
    this.endpoint = cluster.attrEndpoint;
    this.cluster = cluster;
  }
}
