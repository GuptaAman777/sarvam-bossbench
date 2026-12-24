import { useEffect, useState } from "react";
import { Bug, MessageSquare, Play, Save } from "lucide-react";
import type { BossCase, DriftRunResponse } from "../types";
import { WaveformPlayer } from "./WaveformPlayer";

interface Props {
  cases: BossCase[];
  activeCaseId: string;
  onSelectCase: (id: string) => void;
  running: boolean;
  drift: DriftRunResponse | null;
  onRunDrift: (customText?: string) => void;
  onFeedback: (body: { human_vote?: "beta" | "baseline" | "tie" | "both_fail"; user_comment?: string }) => Promise<void>;
  onLogDriftBug: () => void;
}

export function DriftLoopChart({
  cases,
  activeCaseId,
  onSelectCase,
  running,
  drift,
  onRunDrift,
  onFeedback,
  onLogDriftBug,
}: Props) {
  const [promptDraft, setPromptDraft] = useState("");
  const [commentDraft, setCommentDraft] = useState("");
  const [savingNote, setSavingNote] = useState(false);
  const [noteSaved, setNoteSaved] = useState(false);

  const selectedCase = cases.find((c) => c.id === activeCaseId) ?? cases[0];

  useEffect(() => {
    setPromptDraft(drift?.case_id === activeCaseId ? drift.start_text : selectedCase?.text || "");
  }, [activeCaseId, drift?.id, drift?.start_text, drift?.case_id, selectedCase?.text]);

  useEffect(() => {
    setCommentDraft(drift?.user_comment || "");
    setNoteSaved(false);
  }, [drift?.id, drift?.user_comment]);

  const handleSaveNote = async () => {
    if (!drift?.id) return;
    setSavingNote(true);
    try {
      await onFeedback({ user_comment: commentDraft });
      setNoteSaved(true);
      setTimeout(() => setNoteSaved(false), 2000);
    } finally {
      setSavingNote(false);
    }
  };

  const betaHops = drift?.beta.hops ?? [];
  const baseHops = drift?.baseline?.hops ?? [];
  const maxHops = Math.max(betaHops.length, baseHops.length, 4);

  const betaFirst = betaHops[0];
  const betaLast = betaHops[betaHops.length - 1];
  const baseFirst = baseHops[0];
  const baseLast = baseHops[baseHops.length - 1];

  const w = 640;
  const h = 210;
  const padL = 44;
  const padR = 20;
  const padT = 18;
  const padB = 34;

  const xFor = (hopIdx: number) =>
    padL + (hopIdx / Math.max(maxHops - 1, 1)) * (w - padL - padR);
  const yForPct = (val: number) => padT + (1 - Math.max(0, Math.min(1, val))) * (h - padT - padB);

  const linePath = (hops: typeof betaHops, accessor: (hp: (typeof betaHops)[number]) => number) =>
    hops
      .map((hp, idx) => `${idx === 0 ? "M" : "L"} ${xFor(idx).toFixed(1)} ${yForPct(accessor(hp)).toFixed(1)}`)
      .join(" ");

  return (
    <div className="flex flex-col gap-4">
      {/* Control Card */}
      <div className="rounded-lg border border-arcade-border bg-arcade-card p-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="font-pixel text-xs text-white sm:text-sm">BOSS 4: TELEPHONE DRIFT LOOP</h2>
            <p className="mt-1 text-xs text-slate-400">
              4-hop TTS → Saaras v4 STT → TTS degradation cliff comparing{" "}
              <code className="text-arcade-orange">bulbul:v4-pro</code> vs baseline. Switch fixtures or edit the starting prompt.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={activeCaseId}
              onChange={(e) => onSelectCase(e.target.value)}
              className="rounded border border-arcade-border bg-arcade-deep px-2.5 py-1.5 font-mono text-xs text-white"
            >
              {cases.map((c) => (
                <option key={c.id} value={c.id}>
                  T{c.chaos_tier}: {c.label}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => onRunDrift(promptDraft !== selectedCase?.text ? promptDraft : undefined)}
              disabled={running || !promptDraft.trim()}
              className="inline-flex items-center gap-1.5 rounded-md bg-arcade-orange px-4 py-1.5 font-mono text-xs font-bold text-slate-950 hover:bg-orange-400 disabled:opacity-50 arcade-glow-orange"
            >
              <Play className="h-3.5 w-3.5 fill-current" />
              {running ? "LOOPING..." : "RUN 4-HOP DRIFT"}
            </button>
          </div>
        </div>

        <textarea
          value={promptDraft}
          onChange={(e) => setPromptDraft(e.target.value)}
          rows={2}
          className="mt-3 w-full rounded-md border border-arcade-border bg-arcade-deep px-3 py-2 font-mono text-xs text-white focus:border-arcade-orange focus:outline-none"
          placeholder="Starting text for Hop 0..."
        />
        <div className="mt-1 flex flex-wrap justify-between font-mono text-[10px] text-slate-400">
          <span>{promptDraft.length} / 500 chars</span>
          {selectedCase?.invariants && selectedCase.invariants.length > 0 && (
            <span className="text-arcade-cyan">Invariants: {selectedCase.invariants.join(" · ")}</span>
          )}
        </div>
      </div>

      {running && (
        <div className="flex flex-col items-center gap-3 rounded-lg border border-arcade-orange/50 bg-arcade-card p-6 arcade-glow-orange">
          <div className="flex h-12 items-center gap-[4px]">
            {Array.from({ length: 28 }).map((_, i) => (
              <span
                key={i}
                className="wave-bar h-10 w-[4px] rounded-full"
                style={{
                  backgroundColor: i % 2 === 0 ? "#FF6B2B" : "#38BDF8",
                  animationDelay: `${(i % 10) * 80}ms`,
                }}
              />
            ))}
          </div>
          <span className="animate-pulse font-mono text-xs font-bold text-slate-200">
            RUNNING 4-HOP TTS → SAARAS V4 STT → TTS DRIFT LOOP...
          </span>
        </div>
      )}

      {!running && drift && (
        <>
          {/* Quick Compare Summary + Vote & Notes */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <div className="rounded-lg border border-arcade-orange/50 bg-arcade-card p-3 font-mono text-xs">
              <div className="text-[10px] text-arcade-orange">BETA ({drift.beta.model}) DRIFT</div>
              <div className="mt-1 flex items-baseline justify-between">
                <span className="text-slate-400">CER H1 → H{betaHops.length}:</span>
                <span className="font-bold text-white">
                  {betaFirst ? `${(betaFirst.cer * 100).toFixed(1)}%` : "—"} → {betaLast ? `${(betaLast.cer * 100).toFixed(1)}%` : "—"}
                </span>
              </div>
              <div className="mt-0.5 flex items-baseline justify-between">
                <span className="text-slate-400">Duration H1 → H{betaHops.length}:</span>
                <span className="font-bold text-white">
                  {betaFirst ? `${betaFirst.duration_sec.toFixed(2)}s` : "—"} → {betaLast ? `${betaLast.duration_sec.toFixed(2)}s` : "—"}
                </span>
              </div>
            </div>

            <div className="rounded-lg border border-arcade-cyan/50 bg-arcade-card p-3 font-mono text-xs">
              <div className="text-[10px] text-arcade-cyan">BASELINE ({drift.baseline?.model ?? "—"}) DRIFT</div>
              <div className="mt-1 flex items-baseline justify-between">
                <span className="text-slate-400">CER H1 → H{baseHops.length}:</span>
                <span className="font-bold text-white">
                  {baseFirst ? `${(baseFirst.cer * 100).toFixed(1)}%` : "—"} → {baseLast ? `${(baseLast.cer * 100).toFixed(1)}%` : "—"}
                </span>
              </div>
              <div className="mt-0.5 flex items-baseline justify-between">
                <span className="text-slate-400">Duration H1 → H{baseHops.length}:</span>
                <span className="font-bold text-white">
                  {baseFirst ? `${baseFirst.duration_sec.toFixed(2)}s` : "—"} → {baseLast ? `${baseLast.duration_sec.toFixed(2)}s` : "—"}
                </span>
              </div>
            </div>

            <div className="flex flex-col justify-between gap-2 rounded-lg border border-arcade-border bg-arcade-card p-3 font-mono text-xs">
              <div className="flex items-center justify-between">
                <span className="text-[10px] text-slate-400">COMPARE VERDICT</span>
                <button
                  type="button"
                  onClick={onLogDriftBug}
                  className="inline-flex items-center gap-1 rounded border border-amber-400/50 bg-amber-500/10 px-2 py-0.5 text-[10px] font-bold text-amber-300 hover:bg-amber-500/20"
                >
                  <Bug className="h-3 w-3" /> LOG BUG
                </button>
              </div>
              <div className="grid grid-cols-2 gap-1.5 text-[10px]">
                {(
                  [
                    { k: "beta", label: "BETA WINS", active: "bg-arcade-orange text-slate-950 font-bold" },
                    { k: "baseline", label: "BASE WINS", active: "bg-arcade-cyan text-slate-950 font-bold" },
                    { k: "tie", label: "TIE", active: "bg-slate-200 text-slate-950 font-bold" },
                    { k: "both_fail", label: "BOTH FAIL", active: "bg-red-500 text-white font-bold" },
                  ] as const
                ).map((btn) => (
                  <button
                    key={btn.k}
                    type="button"
                    disabled={!drift.id}
                    onClick={() => onFeedback({ human_vote: btn.k })}
                    className={`rounded border px-2 py-1 transition disabled:opacity-40 ${
                      drift.human_vote === btn.k
                        ? `${btn.active} border-transparent`
                        : "border-arcade-border bg-arcade-deep text-slate-300 hover:border-slate-500"
                    }`}
                  >
                    {btn.label}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Drift Notes Box */}
          <div className="rounded-lg border border-arcade-border bg-arcade-card p-3.5">
            <div className="mb-2 flex items-center gap-2 font-mono text-xs font-bold text-slate-200">
              <MessageSquare className="h-4 w-4 text-arcade-cyan" />
              DRIFT LOOP LISTENING NOTES ({drift.case_id})
            </div>
            <div className="flex flex-col gap-2 sm:flex-row">
              <textarea
                value={commentDraft}
                onChange={(e) => {
                  setCommentDraft(e.target.value);
                  setNoteSaved(false);
                }}
                onKeyDown={(e) => {
                  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
                    e.preventDefault();
                    handleSaveNote();
                  }
                }}
                rows={2}
                placeholder="Compare Hop 1 vs Hop 4 voice quality, pauses, dropped words like 'बजे', or speed drift..."
                className="flex-1 rounded-md border border-arcade-border bg-arcade-deep px-3 py-2 text-xs text-white placeholder:text-slate-500 focus:border-arcade-cyan focus:outline-none"
              />
              <button
                type="button"
                onClick={handleSaveNote}
                disabled={savingNote || !drift.id}
                className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-md border border-arcade-cyan/70 bg-arcade-cyan/15 px-3.5 py-2 font-mono text-xs font-bold text-arcade-cyan transition hover:bg-arcade-cyan/25 disabled:opacity-50 sm:w-32"
              >
                <Save className="h-3.5 w-3.5" />
                {savingNote ? "SAVING..." : noteSaved ? "SAVED ✓" : "SAVE NOTE"}
              </button>
            </div>
          </div>

          {/* Chart */}
          <div className="rounded-lg border border-arcade-border bg-arcade-card p-4">
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2 font-mono text-xs">
              <span className="text-slate-300">Entity Survival % (solid/thick) &amp; CER (thin dashed)</span>
              <div className="flex gap-3 text-[11px]">
                <span className="text-arcade-orange">● Beta ({drift.beta.model})</span>
                {drift.baseline && <span className="text-arcade-cyan">● Baseline ({drift.baseline.model})</span>}
              </div>
            </div>

            <svg viewBox={`0 0 ${w} ${h}`} className="w-full rounded border border-arcade-border bg-arcade-deep">
              {[0, 0.25, 0.5, 0.75, 1].map((g) => (
                <g key={g}>
                  <line
                    x1={padL}
                    x2={w - padR}
                    y1={yForPct(g)}
                    y2={yForPct(g)}
                    stroke="rgba(42,47,94,0.7)"
                    strokeDasharray="3 3"
                  />
                  <text x={padL - 8} y={yForPct(g) + 4} textAnchor="end" fontSize="10" fill="#94a3b8">
                    {Math.round(g * 100)}%
                  </text>
                </g>
              ))}

              {Array.from({ length: maxHops }).map((_, idx) => (
                <text key={idx} x={xFor(idx)} y={h - 10} textAnchor="middle" fontSize="11" fill="#cbd5e1">
                  Hop {idx + 1}
                </text>
              ))}

              {betaHops.length > 0 && (
                <>
                  <path d={linePath(betaHops, (hp) => hp.entity_survival_rate)} fill="none" stroke="#FF6B2B" strokeWidth="2.5" />
                  <path d={linePath(betaHops, (hp) => Math.min(1, hp.cer))} fill="none" stroke="#FF6B2B" strokeWidth="1.5" strokeDasharray="5 4" opacity="0.75" />
                  {betaHops.map((hp, idx) => (
                    <circle key={`b-${idx}`} cx={xFor(idx)} cy={yForPct(hp.entity_survival_rate)} r="4.5" fill="#FF6B2B" />
                  ))}
                </>
              )}

              {baseHops.length > 0 && (
                <>
                  <path d={linePath(baseHops, (hp) => hp.entity_survival_rate)} fill="none" stroke="#38BDF8" strokeWidth="2.5" strokeDasharray="8 5" />
                  <path d={linePath(baseHops, (hp) => Math.min(1, hp.cer))} fill="none" stroke="#38BDF8" strokeWidth="1.5" strokeDasharray="3 5" opacity="0.8" />
                  {baseHops.map((hp, idx) => (
                    <circle key={`s-${idx}`} cx={xFor(idx)} cy={yForPct(hp.entity_survival_rate)} r="3" fill="#38BDF8" />
                  ))}
                </>
              )}
            </svg>
          </div>

          {/* Per-hop cards */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {[
              { label: `BETA (${drift.beta.model})`, hops: betaHops, color: "#FF6B2B" },
              ...(drift.baseline ? [{ label: `BASELINE (${drift.baseline.model})`, hops: baseHops, color: "#38BDF8" }] : []),
            ].map((col) => (
              <div key={col.label} className="rounded-lg border border-arcade-border bg-arcade-card p-3.5">
                <div className="mb-2.5 font-mono text-xs font-bold" style={{ color: col.color }}>
                  {col.label}
                </div>
                <div className="flex flex-col gap-2.5">
                  {col.hops.map((hp) => (
                    <div key={hp.hop} className="rounded border border-arcade-border bg-arcade-deep p-2.5">
                      <div className="mb-1 flex items-center justify-between font-mono text-[10px]">
                        <span className="font-bold text-white">HOP {hp.hop}</span>
                        <span className="text-slate-300">
                          CER {(hp.cer * 100).toFixed(1)}% · ENT {Math.round(hp.entity_survival_rate * 100)}%
                          {hp.missing_entities.length > 0 && (
                            <span className="ml-1.5 text-red-300">miss: {hp.missing_entities.join(",")}</span>
                          )}
                        </span>
                      </div>
                      <p className="mb-2 text-xs text-slate-300">{hp.transcript || "(empty)"}</p>
                      <WaveformPlayer
                        audioUrl={hp.audio_url}
                        peaks={hp.waveform_peaks && hp.waveform_peaks.length > 0 ? hp.waveform_peaks : new Array(60).fill(0.45)}
                        anomalies={hp.anomaly_markers || []}
                        accentColor={col.color}
                        compact
                        label={`${hp.duration_sec.toFixed(2)}s`}
                      />
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
