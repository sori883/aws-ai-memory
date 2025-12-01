import { config } from "@/config";

export function rn (name: string) {
  return `${config.prefix}-${name}`;
}