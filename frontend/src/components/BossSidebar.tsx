import {
  Activity,
  Bug,
  Globe,
  Hash,
  Languages,
  PhoneCall,
  Sliders,
  Sparkles,
  Zap,
} from "lucide-react";
import type { ActiveView, BossDefinition } from "../types";

interface Props {
  bosses: BossDefinition[];
  activeView: ActiveView;
  activeTier: 1 | 2 | 3;
  bugsCount: number;
  langSweepDone: number;
  onSelectView: (view: ActiveView) => void;
  onSelectTier: (tier: 1 | 2 | 3) => void;
}

const BOSS_ICONS: Record<string, typeof Languages> = {
  hydra: Languages,
  guillotine: Hash,
  masks: Sparkles,
  telephone: PhoneCall,
  lightning: Zap,
};

export function BossSidebar({
  bosses,
  activeView,
  activeTier,
  bugsCount,
  langSweepDone,
  onSelectView,
  onSelectTier,
}: Props) {
  return (
    <aside className="flex w-full flex-col gap-2.5 lg:w-72 lg:shrink-0">
      <div className="rounded-lg border border-arcade-border bg-arcade-card p-3">
        <div className="mb-2 flex items-center justify-between">
          <span className="font-pixel text-[9px] uppercase tracking-wider text-slate-400">
            5 Boss Levels
          </span>
          <Activity className="h-3.5 w-3.5 text-arcade-orange" />
        </div>

        <div className="flex flex-col gap-2">
          {bosses.map((boss, idx) => {
            const Icon = BOSS_ICONS[boss.icon] || Zap;
            const isActive = activeView === boss.id;
            const passPct = boss.stats.pass_rate_pct;
            const barWidth = passPct === null ? 0 : Math.max(4, Math.round(passPct));
            const barColor =
              passPct === null
                ? "bg-slate-600"
                : passPct >= 80
                ? "bg-arcade-pass"
                : passPct >= 50
                ? "bg-arcade-warn"
                : "bg-arcade-fail";

            return (
              <div
                key={boss.id}
                onClick={() => onSelectView(boss.id as ActiveView)}
                className={`arcade-card-hover cursor-pointer rounded-md border p-2.5 ${
                  isActive
                    ? "border-l-4 border-arcade-orange border-l-arcade-orange bg-arcade-cardAlt arcade-glow-orange"
                    : "border-arcade-border bg-arcade-deep/70 hover:border-slate-500"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span
                      className={`flex h-7 w-7 items-center justify-center rounded border ${
                        isActive
                          ? "border-arcade-orange/60 bg-arcade-orange/20 text-arcade-orange"
                          : "border-arcade-border bg-arcade-card text-arcade-cyan"
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5" />
                    </span>
                    <div>
                      <div className="font-mono text-[10px] text-slate-400">BOSS {idx + 1}</div>
                      <div className="text-xs font-semibold leading-tight text-white">
                        {boss.name}
                      </div>
                    </div>
                  </div>
                  <span className="font-mono text-[10px] text-slate-300">
                    {passPct === null ? "—" : `${Math.round(passPct)}%`}
                  </span>
                </div>

                {/* Retro HP / Pass Bar */}
                <div className="mt-2 h-1.5 w-full overflow-hidden rounded-sm bg-slate-900">
                  <div className={`h-full transition-all ${barColor}`} style={{ width: `${barWidth}%` }} />
                </div>

                <div className="mt-2 flex items-center justify-between gap-1">
                  <div className="flex gap-1">
                    {([1, 2, 3] as const).map((tier) => (
                      <button
                        key={tier}
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelectView(boss.id as ActiveView);
                          onSelectTier(tier);
                        }}
                        className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-semibold transition ${
                          isActive && activeTier === tier
                            ? "bg-arcade-orange text-slate-950"
                            : "bg-slate-800 text-slate-300 hover:bg-slate-700"
                        }`}
                      >
                        T{tier}
                      </button>
                    ))}
                  </div>
                  <span className="font-mono text-[10px] text-slate-500">
                    {boss.stats.runs} run{boss.stats.runs === 1 ? "" : "s"}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Special Views */}
      <button
        onClick={() => onSelectView("lang_sweep")}
        className={`arcade-card-hover flex items-center justify-between rounded-lg border px-3 py-2.5 text-left ${
          activeView === "lang_sweep"
            ? "border-l-4 border-arcade-cyan border-l-arcade-cyan bg-arcade-cardAlt text-white arcade-glow-cyan"
            : "border-arcade-border bg-arcade-card text-slate-200 hover:border-slate-500"
        }`}
      >
        <div className="flex items-center gap-2.5">
          <Globe className="h-4 w-4 text-arcade-cyan" />
          <div>
            <div className="font-mono text-xs font-bold">11-LANG SWEEP</div>
            <div className="text-[11px] text-slate-400">Heatmap incl. od-IN Odia</div>
          </div>
        </div>
        <span className="rounded bg-arcade-cyan/20 px-2 py-0.5 font-mono text-[10px] font-bold text-arcade-cyan">
          {langSweepDone}/11
        </span>
      </button>

      <button
        onClick={() => onSelectView("sandbox")}
        className={`arcade-card-hover flex items-center justify-between rounded-lg border px-3 py-2.5 text-left ${
          activeView === "sandbox"
            ? "border-l-4 border-arcade-orange border-l-arcade-orange bg-arcade-cardAlt text-white arcade-glow-orange"
            : "border-arcade-border bg-arcade-card text-slate-200 hover:border-slate-500"
        }`}
      >
        <div className="flex items-center gap-2.5">
          <Sliders className="h-4 w-4 text-arcade-orange" />
          <div>
            <div className="font-mono text-xs font-bold">CUSTOM SANDBOX</div>
            <div className="text-[11px] text-slate-400">Free-text + Pro tags & controls</div>
          </div>
        </div>
      </button>

      <button
        onClick={() => onSelectView("bugs")}
        className={`arcade-card-hover flex items-center justify-between rounded-lg border px-3 py-2.5 text-left ${
          activeView === "bugs"
            ? "border-l-4 border-amber-400 border-l-amber-400 bg-arcade-cardAlt text-white"
            : "border-arcade-border bg-arcade-card text-slate-200 hover:border-slate-500"
        }`}
      >
        <div className="flex items-center gap-2.5">
          <Bug className="h-4 w-4 text-amber-400" />
          <div>
            <div className="font-mono text-xs font-bold">BUG DOSSIER</div>
            <div className="text-[11px] text-slate-400">P0–P3 triage & curl repros</div>
          </div>
        </div>
        <span className="rounded bg-amber-400/20 px-2 py-0.5 font-mono text-[11px] font-bold text-amber-300">
          {bugsCount}
        </span>
      </button>
    </aside>
  );
}
