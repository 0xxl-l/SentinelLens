import React from "react";
import { ArrowRight, GitBranch } from "lucide-react";
import type { PivotSummary, ProviderResult } from "../types/intel";

interface ProviderConfigBannerProps {
  providerResults: ProviderResult[];
  pivotSummary?: PivotSummary | null;
}

export const ProviderConfigBanner: React.FC<ProviderConfigBannerProps> = ({
  pivotSummary,
}) => {
  const hasPivot =
    pivotSummary &&
    (pivotSummary.stage2_username_target ||
      pivotSummary.stage2_breach_targets.length > 0 ||
      pivotSummary.stage2_ips_enriched.length > 0);

  if (!hasPivot || !pivotSummary) {
    return null;
  }

  return (
    <div className="no-print flex flex-wrap items-center gap-2 rounded-xl border border-[#27272A] bg-[#111114] px-4 py-2.5 text-xs">
      <span className="inline-flex items-center gap-1.5 font-medium text-emerald-400">
        <GitBranch className="h-3.5 w-3.5" />
        2-Stage Pivot Chain
      </span>
      <span className="rounded border border-[#27272A] bg-[#09090B] px-2 py-0.5 font-mono text-[11px] text-[#FAFAFA]">
        Stage 1: {pivotSummary.stage1_discord_id || pivotSummary.stage1_username || "Query"}
      </span>
      {pivotSummary.stage2_username_target && (
        <>
          <ArrowRight className="h-3.5 w-3.5 text-[#71717A]" />
          <span className="rounded border border-[#27272A] bg-[#09090B] px-2 py-0.5 font-mono text-[11px] text-zinc-200">
            Handle: @{pivotSummary.stage2_username_target}
          </span>
        </>
      )}
      {pivotSummary.stage1_emails.length > 0 && (
        <>
          <ArrowRight className="h-3.5 w-3.5 text-[#71717A]" />
          <span className="rounded border border-[#27272A] bg-[#09090B] px-2 py-0.5 font-mono text-[11px] text-amber-300">
            {pivotSummary.stage1_emails.length} email(s)
          </span>
        </>
      )}
      {pivotSummary.stage2_ips_enriched.length > 0 && (
        <>
          <ArrowRight className="h-3.5 w-3.5 text-[#71717A]" />
          <span className="rounded border border-[#27272A] bg-[#09090B] px-2 py-0.5 font-mono text-[11px] text-rose-300">
            {pivotSummary.stage2_ips_enriched.length} IP(s) enriched
          </span>
        </>
      )}
    </div>
  );
};
