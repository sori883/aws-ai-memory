import { config } from "dotenv";
import { z } from "zod";

config();

const envSchema = z.object({
  ACCOUNT_ID: z.string().regex(/^\d{12}$/),
});

const validatedEnv = envSchema.safeParse(process.env);

if (!validatedEnv.success) {
  console.error(
    "❌ Invalid environment variables:",
    validatedEnv.error.format()
  );
  throw new Error("Invalid environment variables");
}

export const env = validatedEnv.data;
