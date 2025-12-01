import * as opensearch from "aws-cdk-lib/aws-opensearchservice";
import * as ec2 from "aws-cdk-lib/aws-ec2";
import * as iam from "aws-cdk-lib/aws-iam";
import { RemovalPolicy } from "aws-cdk-lib";
import { Construct } from "constructs";

import type { configTypes } from "@/config";

interface OpenSearchProps {
  readonly config: configTypes;
  readonly vpc: ec2.IVpc;
  readonly securityGroup: ec2.ISecurityGroup;
}

export class OpenSearch extends Construct {
  public readonly openSearchDomain: opensearch.IDomain;
  public readonly openSearchEndpoint: string;

  constructor(scope: Construct, id: string, props: OpenSearchProps) {
    super(scope, id);
    const { config, vpc, securityGroup } = props;

    // OpenSearchドメイン作成（VPC内、最小構成）
    this.openSearchDomain = new opensearch.Domain(this, "Domain", {
      version: opensearch.EngineVersion.OPENSEARCH_2_11,
      domainName: config.opensearch.domainName,

      // VPC配置（Single-AZなので1つのサブネットのみ）
      vpc,
      vpcSubnets: [
        {
          subnetGroupName: config.vpc.subnet.privateEndpoint, // "PrivateEndpoint"
          availabilityZones: [vpc.availabilityZones[0]], // 最初のAZのみ
        },
      ],
      securityGroups: [securityGroup],

      // 最小インスタンス構成
      capacity: {
        dataNodes: config.opensearch.instanceCount,
        dataNodeInstanceType: config.opensearch.instanceType,
        multiAzWithStandbyEnabled: false, // t3インスタンスタイプは非対応
      },

      // Multi-AZを無効化（t3インスタンスタイプは非対応）
      zoneAwareness: {
        enabled: false,
      },

      // ストレージ
      ebs: {
        enabled: true,
        volumeSize: config.opensearch.volumeSize,
        volumeType: ec2.EbsDeviceVolumeType.GP3,
      },

      // アクセスポリシー（VPC内からのみアクセス可能）
      accessPolicies: [
        new iam.PolicyStatement({
          effect: iam.Effect.ALLOW,
          principals: [new iam.AnyPrincipal()],
          actions: ["es:*"],
          resources: ["*"],
        }),
      ],

      // 試験用なので削除時にドメインも削除
      removalPolicy: RemovalPolicy.DESTROY,

      // ファインゲインドアクセスコントロール無効（簡易化）
      fineGrainedAccessControl: {
        masterUserArn: undefined,
      },

      // ノード間暗号化
      nodeToNodeEncryption: true,

      // 保管時暗号化
      encryptionAtRest: {
        enabled: true,
      },

      // HTTPSのみ
      enforceHttps: true,
    });

    this.openSearchEndpoint = this.openSearchDomain.domainEndpoint;
  }
}
