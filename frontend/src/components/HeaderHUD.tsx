import { Bug, Database, Download, Flame, Settings, ShieldAlert, Zap } from "lucide-react";
import type { HealthResponse } from "../types";

interface Props {
  health: HealthResponse | null;
  exporting: boolean;
  onExport: () => void;
  onOpenBugs: () => void;
  onOpenSettings: () => void;
}

export function HeaderHUD({ health, exporting, onExport, onOpenBugs, onOpenSettings }: Props) {
  const dryRun = health?.dry_run ?? true;
  const liveUsed = health?.live_calls_used ?? 0;
  const maxLive = health?.max_live_api_calls ?? 250;
  const cacheHits = health?.cache_hits ?? 0;
  const bugsLogged = health?.bugs_logged ?? 0;
  const budgetPct = Math.min(100, Math.round((liveUsed / Math.max(maxLive, 1)) * 100));

  return (
    <header className="sticky top-0 z-30 border-b border-arcade-border bg-arcade-deep/95 backdrop-blur">
      <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-3 px-4 py-3">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-arcade-orange/50 bg-arcade-orange/15 text-arcade-orange arcade-glow-orange">
            <Flame className="h-5 w-5" />
          </div>
          <div>
            <h1 className="font-pixel text-[11px] tracking-wider text-white sm:text-xs">
              SARVAM <span className="text-arcade-orange">BOSSBENCH</span>
            </h1>
            <p className="font-mono text-[11px] text-slate-400">
              {health?.beta_tts_model ?? "bulbul:v4-pro"} vs {health?.baseline_tts_model ?? "bulbul:v4-flash"} · {health?.stt_model ?? "saaras:v4"} · {health?.prism_model ?? "sarvam-prism"}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 font-mono text-xs">
          <span
            className={`inline-flex items-center gap-2 rounded-md border px-2.5 py-1 font-semibold ${
              dryRun
                ? "border-arcade-cyan/50 bg-arcade-cyan/10 text-arcade-cyan"
                : "border-arcade-fail/60 bg-arcade-fail/15 text-arcade-fail"
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full hud-dot-pulse ${
                dryRun ? "bg-arcade-cyan" : "bg-red-400"
              }`}
            />
            {dryRun ? <Zap className="h-3.5 w-3.5" /> : <ShieldAlert className="h-3.5 w-3.5" />}
            MODE: {dryRun ? "DRY-RUN" : "LIVE API"}
          </span>

          <div className="flex items-center gap-2 rounded-md border border-arcade-border bg-arcade-card px-2.5 py-1">
            <span className="text-slate-400">LIVE:</span>
            <span className={budgetPct >= 85 ? "font-bold text-arcade-fail" : "font-semibold text-white"}>
              {liveUsed} / {maxLive}
            </span>
            <div className="hidden h-1.5 w-14 overflow-hidden rounded-full bg-slate-800 sm:block">
              <div
                className={`h-full transition-all ${budgetPct >= 85 ? "bg-arcade-fail" : "bg-arcade-orange"}`}
                style={{ width: `${budgetPct}%` }}
              />
            </div>
          </div>

          <span className="inline-flex items-center gap-1.5 rounded-md border border-arcade-border bg-arcade-card px-2.5 py-1 text-emerald-300">
            <Database className="h-3.5 w-3.5" />
            CACHE: {cacheHits} <span className="text-slate-400">(₹0 saved)</span>
          </span>

          <button
            onClick={onOpenBugs}
            className="arcade-btn inline-flex items-center gap-1.5 rounded-md border border-arcade-border bg-arcade-card px-2.5 py-1 text-amber-300 hover:border-amber-400/60"
          >
            <Bug className="h-3.5 w-3.5" />
            BUGS: {bugsLogged}
          </button>

          <button
            onClick={onOpenSettings}
            className="arcade-btn inline-flex items-center gap-1.5 rounded-md border border-arcade-border bg-arcade-card px-2.5 py-1 text-slate-200 hover:border-arcade-cyan"
            title="Settings: call limit, local API key, reset voice cache"
          >
            <Settings className="h-3.5 w-3.5 text-arcade-cyan" />
            SETTINGS
          </button>

          <button
            onClick={onExport}
            disabled={exporting}
            className="arcade-btn inline-flex items-center gap-1.5 rounded-md border border-arcade-orange/80 bg-arcade-orange px-3 py-1.5 font-mono text-xs font-bold text-slate-950 hover:bg-orange-400 disabled:opacity-50 arcade-glow-orange"
          >
            <Download className="h-3.5 w-3.5" />
            {exporting ? "EXPORTING..." : "EXPORT FEEDBACK.md"}
          </button>
        </div>
      </div>
    </header>
  );
}
