import type { DetectedQueryType, QueryType } from "../types/intel";

const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const IPV4_RE = /^(?:\d{1,3}\.){3}\d{1,3}$/;
const IPV6_RE = /^[0-9a-fA-F:]+:[0-9a-fA-F:]*$/;
const SNOWFLAKE_RE = /^\d{17,20}$/;
const MENTION_RE = /^<@!?(\d{17,20})>$/;

export function clientDetectQueryType(input: string, override: QueryType): DetectedQueryType {
  if (override !== "auto") return override;
  let q = input.trim();
  const m = MENTION_RE.exec(q);
  if (m) return "discord_id";
  if (q.startsWith("@")) q = q.replace(/^@+/, "").trim();
  if (!q) return "discord_id";
  if (SNOWFLAKE_RE.test(q)) return "discord_id";
  if (EMAIL_RE.test(q)) return "email";
  if (IPV4_RE.test(q) || (q.includes(":") && IPV6_RE.test(q))) return "ip";
  return "username";
}

export function maskSecret(value: string | null | undefined, visibleChars = 4): string {
  if (!value) return "—";
  if (value.length <= visibleChars * 2) return "•".repeat(value.length);
  return `${value.slice(0, visibleChars)}${"•".repeat(Math.min(12, value.length - visibleChars * 2))}${value.slice(-visibleChars)}`;
}

export function maskEmail(email: string | null | undefined): string {
  if (!email) return "—";
  const [local, domain] = email.split("@");
  if (!domain) return maskSecret(email);
  const visible = local.length > 2 ? local.slice(0, 2) : local.slice(0, 1);
  return `${visible}${"•".repeat(Math.max(3, local.length - visible.length))}@${domain}`;
}

export function formatUtcTimestamp(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toISOString().replace("T", " ").replace(/\.\d+Z$/, " UTC");
}

export const QUERY_TYPE_LABELS: Record<DetectedQueryType, string> = {
  discord_id: "Discord ID",
  username: "Username",
  email: "Email",
  ip: "IP Address",
};
