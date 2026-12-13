import React from "react";
import { ArrowRight, Clock, Cpu, MessageSquare, Users } from "lucide-react";
import type { QueryType, SearchResponse } from "../types/intel";
import { formatUtcTimestamp } from "../lib/format";

interface OverviewTimelineTabProps {
  data: SearchResponse;
  onPivotSearch: (query: string, type?: QueryType) => void;
}

export const OverviewTimelineTab: React.FC<OverviewTimelineTabProps> = ({ data, onPivotSearch }) => {
  const { snowflake, username_history, indexed_messages, related_profiles, profile } = data;

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      {/* Left column: Snowflake + Related Accounts */}
      <div className="space-y-4">
        {/* Snowflake Decoder Card */}
        <div className="rounded-xl border border-[#27272A] bg-[#111114] p-4">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#A1A1AA]">
              <Cpu className="h-3.5 w-3.5" />
              Snowflake Decoder
            </h3>
            {snowflake ? (
              <span className="rounded bg-emerald-500/10 px-2 py-0.5 text-[11px] font-medium text-emerald-400">
                Valid 64-bit ID
              </span>
            ) : (
              <span className="rounded bg-zinc-800 px-2 py-0.5 text-[11px] text-[#71717A]">
                Unavailable
              </span>
            )}
          </div>

          {snowflake ? (
            <dl className="space-y-2.5 text-xs">
              <div className="flex items-center justify-between border-b border-[#27272A]/60 pb-2">
                <dt className="text-[#71717A]">Snowflake ID</dt>
                <dd className="font-mono text-[#FAFAFA]">{snowflake.id}</dd>
              </div>
              <div className="flex items-center justify-between border-b border-[#27272A]/60 pb-2">
                <dt className="text-[#71717A]">Created (UTC)</dt>
                <dd className="font-mono text-[#FAFAFA]">{snowflake.created_at_utc}</dd>
              </div>
              <div className="flex items-center justify-between border-b border-[#27272A]/60 pb-2">
                <dt className="text-[#71717A]">Account Age</dt>
                <dd className="font-mono text-emerald-400">{snowflake.relative_age}</dd>
              </div>
              <div className="grid grid-cols-3 gap-2 pt-1">
                <div className="rounded-lg border border-[#27272A] bg-[#09090B] p-2">
                  <div className="text-[10px] text-[#71717A]">Worker ID</div>
                  <div className="mt-0.5 font-mono text-sm font-medium text-[#FAFAFA]">
                    {snowflake.worker_id}
                  </div>
                </div>
                <div className="rounded-lg border border-[#27272A] bg-[#09090B] p-2">
                  <div className="text-[10px] text-[#71717A]">Process ID</div>
                  <div className="mt-0.5 font-mono text-sm font-medium text-[#FAFAFA]">
                    {snowflake.process_id}
                  </div>
                </div>
                <div className="rounded-lg border border-[#27272A] bg-[#09090B] p-2">
                  <div className="text-[10px] text-[#71717A]">Increment</div>
                  <div className="mt-0.5 font-mono text-sm font-medium text-[#FAFAFA]">
                    {snowflake.increment}
                  </div>
                </div>
              </div>
            </dl>
          ) : (
            <p className="text-xs text-[#71717A]">
              No valid Discord Snowflake was matched or linked to this query.
            </p>
          )}
        </div>

        {/* Tracking Metadata & Correlated Discord Profiles */}
        <div className="rounded-xl border border-[#27272A] bg-[#111114] p-4">
          <h3 className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#A1A1AA]">
            <Users className="h-3.5 w-3.5" />
            Tracked &amp; Linked Accounts
          </h3>

          {profile && profile.discord_id && (
            <div className="mb-3 rounded-lg border border-[#27272A] bg-[#09090B] p-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-medium text-[#FAFAFA]">
                  {profile.current_username || "Unknown Handle"}
                </span>
                <span className="rounded bg-zinc-800 px-1.5 py-0.5 text-[10px] text-[#A1A1AA]">
                  Primary
                </span>
              </div>
              <div className="mt-1 font-mono text-[11px] text-[#71717A]">{profile.discord_id}</div>
              <div className="mt-2 flex items-center justify-between text-[11px] text-[#71717A]">
                <span>First: {formatUtcTimestamp(profile.first_seen)}</span>
              </div>
              <div className="text-[11px] text-[#71717A]">
                Last: {formatUtcTimestamp(profile.last_seen)}
              </div>
            </div>
          )}

          {related_profiles.length > 0 ? (
            <div className="space-y-2">
              {related_profiles.map((rel) => (
                <button
                  key={rel.discord_id}
                  type="button"
                  onClick={() => onPivotSearch(rel.discord_id, "discord_id")}
                  className="flex w-full items-center justify-between rounded-lg border border-[#27272A] bg-[#09090B] p-2.5 text-left text-xs transition hover:border-zinc-600"
                >
                  <div className="min-w-0">
                    <div className="font-medium text-[#FAFAFA]">
                      {rel.current_username || rel.global_name || "Linked Account"}
                    </div>
                    <div className="truncate font-mono text-[11px] text-[#71717A]">
                      {rel.discord_id}
                    </div>
                  </div>
                  <span className="ml-2 shrink-0 rounded border border-amber-500/30 bg-amber-500/10 px-1.5 py-0.5 text-[10px] text-amber-400">
                    Pivot →
                  </span>
                </button>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[#71717A]">
              No secondary Discord accounts linked via shared emails or IPs.
            </p>
          )}
        </div>
      </div>

      {/* Middle + Right: Chronological Username History + Indexed Messages */}
      <div className="space-y-4 lg:col-span-2">
        {/* Username History */}
        <div className="rounded-xl border border-[#27272A] bg-[#111114] p-4">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#A1A1AA]">
              <Clock className="h-3.5 w-3.5" />
              Username &amp; Handle Timeline
            </h3>
            <span className="font-mono text-xs text-[#71717A]">
              {username_history.length} event(s)
            </span>
          </div>

          {username_history.length > 0 ? (
            <div className="space-y-2.5">
              {username_history.map((entry) => (
                <div
                  key={entry.id}
                  className="flex flex-col justify-between gap-2 rounded-lg border border-[#27272A] bg-[#09090B] px-3.5 py-2.5 text-xs sm:flex-row sm:items-center"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-[#A1A1AA]">
                      {entry.old_username || "—"}
                    </span>
                    <ArrowRight className="h-3.5 w-3.5 text-[#71717A]" />
                    <button
                      type="button"
                      onClick={() => onPivotSearch(entry.new_username, "username")}
                      className="font-mono font-medium text-[#FAFAFA] hover:underline"
                    >
                      {entry.new_username}
                    </button>
                    <span className="rounded border border-[#27272A] px-1.5 py-0.5 font-mono text-[10px] text-[#71717A]">
                      {entry.discord_id}
                    </span>
                  </div>
                  <div className="font-mono text-[11px] text-[#71717A] whitespace-nowrap">
                    {formatUtcTimestamp(entry.changed_at)}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[#71717A]">No username history recorded for this target.</p>
          )}
        </div>

        {/* Indexed Messages & Activity */}
        <div className="rounded-xl border border-[#27272A] bg-[#111114] p-4">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#A1A1AA]">
              <MessageSquare className="h-3.5 w-3.5" />
              Indexed Activity &amp; Messages
            </h3>
            <span className="font-mono text-xs text-[#71717A]">
              {indexed_messages.length} message(s)
            </span>
          </div>

          {indexed_messages.length > 0 ? (
            <div className="max-h-96 space-y-2.5 overflow-y-auto pr-1">
              {indexed_messages.map((msg) => (
                <div
                  key={msg.message_id}
                  className="rounded-lg border border-[#27272A] bg-[#09090B] p-3 text-xs"
                >
                  <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#71717A]">
                    <div className="flex flex-wrap items-center gap-2 font-mono">
                      <span className="text-zinc-300">UID:{msg.discord_id}</span>
                      {msg.guild_id && <span>Guild:{msg.guild_id}</span>}
                      {msg.channel_id && <span>Chan:{msg.channel_id}</span>}
                    </div>
                    <span className="font-mono">{formatUtcTimestamp(msg.created_at)}</span>
                  </div>
                  <p className="font-mono text-xs leading-relaxed text-[#FAFAFA]">{msg.content}</p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[#71717A]">No indexed Discord messages found for this target.</p>
          )}
        </div>
      </div>
    </div>
  );
};
