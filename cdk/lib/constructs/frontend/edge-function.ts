import * as path from "path";
import * as cdk from "aws-cdk-lib";
import * as iam from "aws-cdk-lib/aws-iam";
import * as lambda from "aws-cdk-lib/aws-lambda";
import { Construct } from "constructs";
import type { configTypes } from "@/config";

interface EdgeFunctionProps {
  readonly config: configTypes["edgeFunction"]["cf"];
}

export class EdgeFunction extends Construct {
  public readonly functionVersion: lambda.IVersion;

  constructor(scope: Construct, id: string, props: EdgeFunctionProps) {
    super(scope, id);
    const { config } = props;

    // Lambda@Edge用のIAMロールを作成
    // lambda.amazonaws.comとedgelambda.amazonaws.comの両方を信頼する必要がある
    const edgeRole = new iam.Role(this, "EdgeFunctionRole", {
      assumedBy: new iam.CompositePrincipal(
        new iam.ServicePrincipal("lambda.amazonaws.com"),
        new iam.ServicePrincipal("edgelambda.amazonaws.com")
      ),
      managedPolicies: [
        iam.ManagedPolicy.fromAwsManagedPolicyName(
          "service-role/AWSLambdaBasicExecutionRole"
        ),
      ],
    });

    // Lambda@Edge関数を作成
    const edgeFunction = new lambda.Function(this, "Function", {
      runtime: config.runtime,
      handler: config.handler,
      code: lambda.Code.fromAsset(path.join(__dirname, config.codePath)),
      memorySize: config.memory,
      timeout: cdk.Duration.seconds(config.timeout),
      role: edgeRole, // カスタムロールを使用
    });

    // Lambda@Edgeはバージョン指定が必須
    this.functionVersion = edgeFunction.currentVersion;
  }
}
