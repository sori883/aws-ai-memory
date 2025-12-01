#!/usr/bin/env node
import * as cdk from "aws-cdk-lib/core";

import { config } from "@/config";
import { MainStack } from "../lib/main-stack";
import { EdgeStack } from "../lib/edge-function-stack";

const app = new cdk.App();

// Lambda@Edge関数
const edgeStack = new EdgeStack(app, "EdgeFunction3", {
env: { account: config.env.ACCOUNT_ID, region: config.regionUS },
  crossRegionReferences: true,
});


new MainStack(app, "Main3", {
  env: { account: config.env.ACCOUNT_ID, region: config.region },
  config,
  crossRegionReferences: true,
  edgeFunctionVersion: edgeStack.edgeFunction.functionVersion,
});
