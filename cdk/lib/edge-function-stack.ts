import type { StackProps } from "aws-cdk-lib";
import { Stack } from "aws-cdk-lib";
import type { Construct } from "constructs";

import { config } from "@/config";
import { EdgeFunction } from "./constructs/frontend/edge-function";

/**
 * Lambda@Edge関数用のスタック
 * Lambda@Edgeはus-east-1リージョンでのみ作成可能
 */
export class EdgeStack extends Stack {
  public readonly edgeFunction: EdgeFunction;

  constructor(scope: Construct, id: string, props?: StackProps) {
    super(scope, id, props);

    this.edgeFunction = new EdgeFunction(this, "EdgeFunction", {config: config.edgeFunction.cf });
  }
}