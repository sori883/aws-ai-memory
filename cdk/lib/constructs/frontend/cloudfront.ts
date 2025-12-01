import { Construct } from "constructs";
import * as cloudfront from "aws-cdk-lib/aws-cloudfront";
import * as origins from "aws-cdk-lib/aws-cloudfront-origins";
import type * as lambda from "aws-cdk-lib/aws-lambda";
import * as cdk from "aws-cdk-lib";
import * as path from "path";
import type { configTypes } from "@/config";

interface CloudFrontDistributionProps {
  readonly config: configTypes["cloudfront"];
  readonly functionUrl: lambda.IFunctionUrl;
  readonly edgeFunctionVersion: lambda.IVersion;
}

export class CloudFrontDistribution extends Construct {
  public readonly distribution: cloudfront.IDistribution;

  constructor(scope: Construct, id: string, props: CloudFrontDistributionProps) {
    super(scope, id);
    const { config, functionUrl, edgeFunctionVersion } = props;

    // FunctionUrlOrigin.withOriginAccessControl()を使用してOAC統合
    const origin = origins.FunctionUrlOrigin.withOriginAccessControl(
      functionUrl,
      {
        connectionTimeout: cdk.Duration.seconds(config.function.connectionTimeout),
        readTimeout: cdk.Duration.seconds(config.function.readTimeout),
      }
    );

    // Function の作成
    const cloudfrontFunction = new cloudfront.Function(
      this,
      "Function",
      {
        code: cloudfront.FunctionCode.fromFile({
          filePath: path.join(__dirname, config.function.codePath),
        }),
        runtime: config.function.runtime
      }
    );

    // カスタムOrigin Request Policyを作成
    const originRequestPolicy = new cloudfront.OriginRequestPolicy(
      this,
      "ForwardOriginalHost",
      {
        originRequestPolicyName: "ForwardOriginalHost",
        comment: "Forward X-Original-Host to Lambda Function URL",
        headerBehavior: cloudfront.OriginRequestHeaderBehavior.allowList(
          "X-Original-Host"
        ),
        cookieBehavior: cloudfront.OriginRequestCookieBehavior.none(),
        queryStringBehavior: cloudfront.OriginRequestQueryStringBehavior.all(),
      }
    );

    // CloudFront Distribution作成
    this.distribution = new cloudfront.Distribution(this, "Distribution", {
      defaultBehavior: {
        origin,
        viewerProtocolPolicy: cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
        allowedMethods: cloudfront.AllowedMethods.ALLOW_ALL,
        cachePolicy: cloudfront.CachePolicy.CACHING_DISABLED,
        originRequestPolicy: originRequestPolicy,
        // CloudFront FunctionをViewer Requestで実行
        functionAssociations: [
          {
            function: cloudfrontFunction,
            eventType: cloudfront.FunctionEventType.VIEWER_REQUEST,
          },
        ],
        // Lambda@EdgeでOrigin Requestイベントを処理
        edgeLambdas: [
          {
            functionVersion: edgeFunctionVersion,
            eventType: cloudfront.LambdaEdgeEventType.ORIGIN_REQUEST,
            includeBody: true, // リクエストボディをLambda@Edgeに渡す
          },
        ],
      },
      httpVersion: cloudfront.HttpVersion.HTTP2_AND_3,
    });
  }
}