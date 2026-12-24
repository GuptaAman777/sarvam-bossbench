import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, Bug, CheckCircle2, Dices, Eye, EyeOff, MessageSquare, Play, Save, Scale, Sparkles, Trash2, XCircle } from "lucide-react";
import type { BattleRunResponse, SideResult } from "../types";
import { LoadingWave } from "./LoadingWave";
import { WaveformPlayer } from "./WaveformPlayer";
import { XRayDrawer } from "./XRayDrawer";

interface Props {
  title: string;
  subtitle: string;
  promptText: string;
  onPromptChange: (val: string) => void;
  chaosTier: 1 | 2 | 3;
  onTierChange: (tier: 1 | 2 | 3) => void;
  showTierSelector?: boolean;
  invariants?: string[];
  maxChars: number;
  running: boolean;
  generating?: boolean;
  clearingAudio?: boolean;
  aiLabel?: string;
  battle: BattleRunResponse | null;
  onRunBattle: (forceRefresh?: boolean) => void;
  onQuickGenerate?: (customHint?: string) => void;
  onClearAudio?: () => Promise<void> | void;
  onVote: (vote: "beta" | "baseline" | "tie" | "both_fail") => void;
  onSaveComment: (comment: string) => Promise<void>;
  onLogBug: (side: SideResult) => void;
  extraControls?: React.ReactNode;
}

function StatusBadge({ status }: { status: "PASS" | "WARN" | "FAIL" }) {
  if (status === "PASS") {
    return (
      <span className="inline-flex items-center gap-1 rounded bg-emerald-500/20 px-2 py-0.5 font-mono text-[10px] font-bold text-emerald-300">
        <CheckCircle2 className="h-3 w-3" /> PASS
      </span>
    );
  }
  if (status === "WARN") {
    return (
      <span className="inline-flex items-center gap-1 rounded bg-amber-500/20 px-2 py-0.5 font-mono text-[10px] font-bold text-amber-300">
        <AlertTriangle className="h-3 w-3" /> WARN
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded bg-red-500/20 px-2 py-0.5 font-mono text-[10px] font-bold text-red-300">
      <XCircle className="h-3 w-3" /> FAIL
    </span>
  );
}

export function ArenaSplitView({
  title,
  subtitle,
  promptText,
  onPromptChange,
  chaosTier,
  onTierChange,
  showTierSelector = true,
  invariants,
  maxChars,
  running,
  generating = false,
  clearingAudio = false,
  aiLabel = "AI 105B",
  battle,
  onRunBattle,
  onQuickGenerate,
  onClearAudio,
  onVote,
  onSaveComment,
  onLogBug,
  extraControls,
}: Props) {
  const [blindMode, setBlindMode] = useState(false);
  const [commentDraft, setCommentDraft] = useState("");
  const [savingNote, setSavingNote] = useState(false);
  const [noteSaved, setNoteSaved] = useState(false);
  const [confirmClear, setConfirmClear] = useState(false);
  const [showAiBox, setShowAiBox] = useState(false);
  const [aiHintDraft, setAiHintDraft] = useState("");

  useEffect(() => {
    setCommentDraft(battle?.user_comment || "");
    setNoteSaved(false);
    setConfirmClear(false);
  }, [battle?.id, battle?.user_comment]);

  useEffect(() => {
    if (!confirmClear) return;
    const t = setTimeout(() => setConfirmClear(false), 4000);
    return () => clearTimeout(t);
  }, [confirmClear]);

  const handleSaveNote = async () => {
    if (!battle) return;
    setSavingNote(true);
    try {
      await onSaveComment(commentDraft);
      setNoteSaved(true);
      setTimeout(() => setNoteSaved(false), 2000);
    } finally {
      setSavingNote(false);
    }
  };

  // Deterministically randomize Challenger A/B placement per battle run ID
  const swapSides = useMemo(() => {
    if (!battle) return false;
    const last = battle.id.charCodeAt(battle.id.length - 1);
    return last % 2 === 1;
  }, [battle]);

  const blindHidden = blindMode && Boolean(battle) && !battle?.blind_human_vote;
  const charOver = promptText.length > maxChars;

  const leftSide = battle ? (blindMode && swapSides ? battle.beta : battle.baseline) : null;
  const rightSide = battle ? (blindMode && swapSides ? battle.baseline : battle.beta) : null;

  const prismWinner = battle?.prism_verdict?.answers?.winner;
  const prismTopProb =
    prismWinner && prismWinner.choice ? (prismWinner.probabilities[prismWinner.choice] ?? 0) * 100 : 0;
  const prismImprov = battle?.prism_verdict?.answers?.improvisation_quality;
  const prismImprovProb =
    prismImprov && prismImprov.choice ? (prismImprov.probabilities[prismImprov.choice] ?? 0) * 100 : 0;
  const basePrismImprov = battle?.prism_verdict?.answers?.baseline_improvisation_quality;
  const basePrismImprovProb =
    basePrismImprov && basePrismImprov.choice ? (basePrismImprov.probabilities[basePrismImprov.choice] ?? 0) * 100 : 0;

  const isEquivalentDiffToken = (ref: string, hyp: string, normalizedMatches: string[]): boolean => {
    const r = ref.trim();
    const h = hyp.trim();
    // Ignore pure whitespace differences (e.g. "080 12345678" -> "08012345678", "sbin0001234" -> "sbi n0001234")
    if (r && h && r.replace(/\s+/g, "").toLowerCase() === h.replace(/\s+/g, "").toLowerCase()) return true;
    // 24h -> 12h hour token (e.g. "17" -> "5" when 17:45 was normalized to 5:45)
    if (/^\d{1,2}$/.test(r) && /^\d{1,2}$/.test(h)) {
      const rn = Number(r);
      const hn = Number(h);
      if ((rn % 12 || 12) === hn && normalizedMatches.some((m) => m.includes("12h_time"))) return true;
    }
    // Trailing-zero decimal (e.g. "678.50" -> "678.5")
    if (/^\d+\.\d+$/.test(r) && /^\d+\.\d+$/.test(h) && Number(r) === Number(h)) return true;
    return normalizedMatches.some((nm) => {
      const rawEnt = nm.split(" ")[0].replace(/[.,₹:]/g, "");
      const rc = r.replace(/[.,₹:]/g, "");
      return Boolean(rc && rawEnt.includes(rc));
    });
  };

  const renderCard = (side: SideResult, slotLabel: string, showDeltas: boolean) => {
    const isBeta = side.side === "beta";
    const sttFailed = (side.stt.http_status ?? 200) >= 400 || !side.stt.transcript.trim();
    const rawSideImprov = isBeta ? prismImprov : basePrismImprov;
    const rawSideImprovProb = isBeta ? prismImprovProb : basePrismImprovProb;
    // Never award GOOD IMPROV on failed/empty STT or low-confidence (<50%) Prism splits!
    const sideImprov =
      !sttFailed && rawSideImprov && rawSideImprovProb >= 50 ? rawSideImprov : undefined;
    const accent = blindHidden ? "#94a3b8" : isBeta ? "#FF6B2B" : "#38BDF8";
    const borderClass = blindHidden
      ? "border-arcade-border"
      : isBeta
      ? "border-arcade-orange/60 arcade-glow-orange"
      : "border-arcade-cyan/50 arcade-glow-cyan";

    return (
      <div className={`flex flex-col gap-3 rounded-lg border bg-arcade-card p-4 ${borderClass}`}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="font-mono text-[10px] uppercase tracking-wider text-slate-400">
              {blindHidden ? slotLabel : isBeta ? "Challenger (Beta)" : "Baseline (Public)"}
            </div>
            <div className="font-mono text-sm font-bold" style={{ color: accent }}>
              {blindHidden ? "Identity Hidden" : side.model}
            </div>
          </div>

          <div className="flex items-center gap-1.5">
            {!blindHidden && sideImprov && (sideImprov.choice === "GOOD_IMPROVISATION" || sideImprov.choice === "EXACT_MATCH") && (
              <span className="rounded border border-emerald-400/50 bg-emerald-500/20 px-1.5 py-0.5 font-mono text-[10px] font-bold text-emerald-300">
                {sideImprov.choice === "GOOD_IMPROVISATION" ? "GOOD IMPROV ✓" : "EXACT MATCH ✓"}
              </span>
            )}
            {!blindHidden && !sideImprov && side.text_eval.normalized_matches && side.text_eval.normalized_matches.length > 0 && side.text_eval.entity_survival_rate === 1 && (
              <span className="rounded border border-emerald-400/50 bg-emerald-500/20 px-1.5 py-0.5 font-mono text-[10px] font-bold text-emerald-300">
                GOOD NORM ✓
              </span>
            )}
            {side.cached && (
              <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[10px] text-emerald-300">
                CACHED
              </span>
            )}
            <StatusBadge status={side.verdict.status} />
          </div>
        </div>

        {/* Aligned delta / comparison row so waveforms stay horizontally locked */}
        {!blindHidden && battle && (
          <div className="flex min-h-[22px] flex-wrap items-center gap-1.5 font-mono text-[10px]">
            {showDeltas ? (
              <>
                <span
                  className={`rounded px-2 py-0.5 ${
                    battle.deltas.ttfa_ms_delta <= 0
                      ? "bg-emerald-500/15 text-emerald-300"
                      : "bg-amber-500/15 text-amber-300"
                  }`}
                >
                  TTFA {battle.deltas.ttfa_ms_delta <= 0 ? "" : "+"}
                  {battle.deltas.ttfa_ms_delta}ms
                </span>
                <span
                  className={`rounded px-2 py-0.5 ${
                    battle.deltas.entity_survival_delta >= 0
                      ? "bg-emerald-500/15 text-emerald-300"
                      : "bg-red-500/15 text-red-300"
                  }`}
                >
                  Entity {battle.deltas.entity_survival_delta >= 0 ? "+" : ""}
                  {Math.round(battle.deltas.entity_survival_delta * 100)}%
                </span>
                {side.dsp.clipping_count > 0 && (
                  <span className="rounded bg-red-500/20 px-2 py-0.5 font-bold text-red-300">
                    Clipped ({side.dsp.clipping_count})
                  </span>
                )}
                {side.dsp.abrupt_cutoff_flag && (
                  <span className="rounded bg-red-500/20 px-2 py-0.5 font-bold text-red-300">
                    Tail Cutoff!
                  </span>
                )}
              </>
            ) : (
              <span className="rounded bg-arcade-deep px-2 py-0.5 text-slate-400">
                Reference baseline ({side.dsp.sample_rate} Hz · {side.endpoint})
              </span>
            )}
          </div>
        )}

        <WaveformPlayer
          audioUrl={side.audio_url}
          peaks={side.dsp.waveform_peaks}
          anomalies={side.dsp.anomaly_markers}
          accentColor={accent}
        />

        {/* DSP Badge Row */}
        <div className="grid grid-cols-3 gap-1.5 font-mono text-[11px] sm:grid-cols-6">
          <div className="rounded border border-arcade-border bg-arcade-deep p-1.5 text-center">
            <div className="text-[9px] text-slate-400">TTFA</div>
            <div className="font-semibold text-white">{Math.round(side.dsp.ttfa_ms)}ms</div>
          </div>
          <div className="rounded border border-arcade-border bg-arcade-deep p-1.5 text-center">
            <div className="text-[9px] text-slate-400">LAT</div>
            <div className="font-semibold text-white">{Math.round(side.dsp.total_latency_ms)}ms</div>
          </div>
          <div className="rounded border border-arcade-border bg-arcade-deep p-1.5 text-center">
            <div className="text-[9px] text-slate-400">RTF</div>
            <div className={`font-semibold ${side.dsp.rtf > 1 ? "text-amber-300" : "text-white"}`}>
              {side.dsp.rtf.toFixed(2)}
            </div>
          </div>
          <div className="rounded border border-arcade-border bg-arcade-deep p-1.5 text-center">
            <div className="text-[9px] text-slate-400">PEAK</div>
            <div className={`font-semibold ${side.dsp.peak_dbfs >= -0.1 ? "text-red-300" : "text-white"}`}>
              {side.dsp.peak_dbfs.toFixed(1)}dB
            </div>
          </div>
          <div className="rounded border border-arcade-border bg-arcade-deep p-1.5 text-center">
            <div className="text-[9px] text-slate-400">CUTOFF</div>
            <div className={`font-semibold ${side.dsp.abrupt_cutoff_flag ? "text-red-300" : "text-emerald-300"}`}>
              {side.dsp.abrupt_cutoff_flag ? "FAIL" : "OK"}
            </div>
          </div>
          <div className="rounded border border-arcade-border bg-arcade-deep p-1.5 text-center">
            <div className="text-[9px] text-slate-400">CPS</div>
            <div className="font-semibold text-white">{side.dsp.chars_per_sec.toFixed(1)}</div>
          </div>
        </div>

        {/* Saaras Round-Trip Transcript Diff */}
        <div className="rounded-md border border-arcade-border bg-arcade-deep p-2.5">
          <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2 font-mono text-[10px]">
            <span className="text-slate-400">SAARAS V4 ROUND-TRIP ({side.stt.mode})</span>
            <span className="text-slate-300">
              WER <b className={side.text_eval.wer > 0.25 ? "text-red-300" : "text-emerald-300"}>{(side.text_eval.wer * 100).toFixed(1)}%</b>
              {" · "}CER <b>{(side.text_eval.cer * 100).toFixed(1)}%</b>
              {" · "}ENT <b className={side.text_eval.entity_survival_rate < 1 ? "text-amber-300" : "text-emerald-300"}>{Math.round(side.text_eval.entity_survival_rate * 100)}%</b>
            </span>
          </div>

          <div className="flex flex-wrap gap-1 text-xs leading-relaxed">
            {sttFailed ? (
              <div className="w-full rounded border border-amber-500/50 bg-amber-950/35 px-2.5 py-2 font-mono text-[11px] text-amber-200">
                <strong>STT unavailable (HTTP {side.stt.http_status ?? "err"})</strong>
                {side.dsp.duration_sec > 30
                  ? ` — audio is ${side.dsp.duration_sec.toFixed(1)}s, which exceeds Saaras v4 sync REST's 30s limit. Audio itself is intact — click Play to listen!`
                  : " — transcript could not be evaluated. Click Play to listen directly."}
              </div>
            ) : side.text_eval.word_diff.length === 0 ? (
              <span className="italic text-slate-500">No transcript returned.</span>
            ) : (
              side.text_eval.word_diff.map((tok, i) => {
                if (tok.op === "equal") {
                  return (
                    <span key={i} className="text-slate-200">
                      {tok.hyp}
                    </span>
                  );
                }
                const normHits = side.text_eval.normalized_matches || [];
                const isGoodNormalized =
                  tok.op === "replace" && isEquivalentDiffToken(tok.ref, tok.hyp, normHits);
                const isAiGoodImprov =
                  !blindHidden &&
                  (sideImprov?.choice === "GOOD_IMPROVISATION" ||
                    (!sideImprov && normHits.length > 0 && side.text_eval.entity_survival_rate === 1 && !side.text_eval.leaked_tags.length));

                if (tok.op === "delete") {
                  return (
                    <span key={i} className="rounded bg-red-500/20 px-1 text-red-300 line-through" title={`Dropped: ${tok.ref}`}>
                      {tok.ref}
                    </span>
                  );
                }
                if (tok.op === "insert") {
                  return (
                    <span
                      key={i}
                      className={`rounded px-1 ${
                        isAiGoodImprov
                          ? "border border-emerald-400/50 bg-emerald-500/20 text-emerald-300"
                          : "bg-amber-500/20 text-amber-200"
                      }`}
                      title={isAiGoodImprov ? "AI judged good improvisation" : "Inserted / leaked"}
                    >
                      +{tok.hyp}
                    </span>
                  );
                }
                if (isGoodNormalized || isAiGoodImprov) {
                  return (
                    <span
                      key={i}
                      className="rounded border border-emerald-400/50 bg-emerald-500/20 px-1 text-emerald-200"
                      title={isGoodNormalized ? `Accepted spoken normalization (${tok.ref} → ${tok.hyp})` : "AI judged good improvisation"}
                    >
                      <span className="opacity-70">{tok.ref}</span> → {tok.hyp}
                    </span>
                  );
                }
                return (
                  <span key={i} className="rounded bg-red-500/20 px-1 text-red-200" title={`Expected: ${tok.ref}`}>
                    <span className="line-through opacity-60">{tok.ref}</span> → {tok.hyp}
                  </span>
                );
              })
            )}
          </div>

          {side.text_eval.normalized_matches && side.text_eval.normalized_matches.length > 0 && (
            <div className="mt-1.5 font-mono text-[10px] text-emerald-300">
              Accepted spoken normalizations: {side.text_eval.normalized_matches.join(", ")}
            </div>
          )}
          {!sttFailed && side.text_eval.missing_entities.length > 0 && (
            <div className="mt-2 font-mono text-[10px] text-red-300">
              Missing entities: {side.text_eval.missing_entities.join(", ")}
            </div>
          )}
          {!sttFailed && side.text_eval.leaked_tags.length > 0 && (
            <div className="mt-1 font-mono text-[10px] text-amber-300">
              Leaked tags spoken aloud: {side.text_eval.leaked_tags.join(", ")}
            </div>
          )}
          {!blindHidden && side.warnings.length > 0 && (
            <div className="mt-1 font-mono text-[10px] text-amber-300">
              API warning: {side.warnings.join(" | ")}
            </div>
          )}
        </div>

        {/* Footer actions */}
        <div className="flex items-center justify-between gap-2 pt-0.5">
          <div className="flex flex-wrap gap-1">
            {side.verdict.anomaly_flags.slice(0, 4).map((f) => (
              <span
                key={f}
                className={`rounded px-1.5 py-0.5 font-mono text-[9px] font-semibold ${
                  f.startsWith("P0_") || f.startsWith("P1_")
                    ? "bg-red-500/20 text-red-300"
                    : "bg-amber-500/15 text-amber-300"
                }`}
              >
                {f}
              </span>
            ))}
          </div>

          {!blindHidden && (
            <button
              type="button"
              onClick={() => onLogBug(side)}
              className="inline-flex shrink-0 items-center gap-1 rounded border border-amber-400/50 bg-amber-500/10 px-2.5 py-1 font-mono text-[10px] font-bold text-amber-300 hover:bg-amber-500/20"
            >
              <Bug className="h-3 w-3" /> LOG BUG
            </button>
          )}
        </div>
      </div>
    );
  };

  return (
    <div className="flex flex-col gap-4">
      {/* Control Strip */}
      <div className="rounded-lg border border-arcade-border bg-arcade-card p-4">
        <div className="mb-3 flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="font-pixel text-xs text-white sm:text-sm">{title}</h2>
            <p className="mt-1 text-xs text-slate-400">{subtitle}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {showTierSelector && (
              <div className="flex rounded-md border border-arcade-border bg-arcade-deep p-0.5 font-mono text-xs">
                {([1, 2, 3] as const).map((tier) => (
                  <button
                    key={tier}
                    type="button"
                    onClick={() => onTierChange(tier)}
                    className={`rounded px-2.5 py-1 font-semibold transition ${
                      chaosTier === tier
                        ? "bg-arcade-orange text-slate-950"
                        : "text-slate-400 hover:text-white"
                    }`}
                  >
                    TIER {tier}
                  </button>
                ))}
              </div>
            )}

            <button
              type="button"
              onClick={() => setBlindMode((b) => !b)}
              className={`arcade-btn inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 font-mono text-xs font-semibold ${
                blindMode
                  ? "border-purple-400/70 bg-purple-500/20 text-purple-200"
                  : "border-arcade-border bg-arcade-deep text-slate-300 hover:border-slate-500"
              }`}
            >
              {blindMode ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
              BLIND A/B
            </button>

            {onQuickGenerate && (
              <button
                type="button"
                onClick={() => setShowAiBox((v) => !v)}
                disabled={generating || running}
                title={`Describe a custom prompt or leave blank to generate randomly using ${aiLabel}`}
                className={`arcade-btn inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 font-mono text-xs font-bold disabled:opacity-50 ${
                  showAiBox
                    ? "border-emerald-400 bg-emerald-500/30 text-emerald-100"
                    : "border-emerald-400/60 bg-emerald-500/15 text-emerald-200 hover:bg-emerald-500/25"
                }`}
              >
                <Dices className={`h-3.5 w-3.5 ${generating ? "animate-pulse" : ""}`} />
                {generating ? "GEN..." : aiLabel}
              </button>
            )}

            {battle && onClearAudio && (battle.baseline.audio_url || battle.beta.audio_url) && (
              <button
                type="button"
                disabled={running || clearingAudio}
                onClick={() => {
                  if (!confirmClear) {
                    setConfirmClear(true);
                    return;
                  }
                  setConfirmClear(false);
                  onClearAudio();
                }}
                title="Delete cached WAV files for BOTH Baseline and Beta variants of this battle (votes & notes preserved)"
                className={`arcade-btn inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 font-mono text-xs font-bold disabled:opacity-50 ${
                  confirmClear
                    ? "border-red-400 bg-red-500/25 text-red-200 animate-pulse"
                    : "border-arcade-border bg-arcade-deep text-slate-300 hover:border-red-400/60 hover:text-red-300"
                }`}
              >
                <Trash2 className="h-3.5 w-3.5" />
                {clearingAudio ? "CLEARING..." : confirmClear ? "CONFIRM?" : "CLEAR AUDIO"}
              </button>
            )}

            <button
              type="button"
              onClick={() => onRunBattle(false)}
              disabled={running || !promptText.trim()}
              className="arcade-btn inline-flex items-center gap-1.5 rounded-md bg-arcade-orange px-4 py-1.5 font-mono text-xs font-bold text-slate-950 hover:bg-orange-400 disabled:opacity-50 arcade-glow-orange"
            >
              <Play className="h-3.5 w-3.5 fill-current" />
              {running ? "RUNNING..." : "RUN BATTLE"}
            </button>
          </div>
        </div>

        {/* Inline AI Prompt Instruction Box (smooth accordion, leave blank for random) */}
        {onQuickGenerate && (
          <div className="accordion-panel" data-open={showAiBox ? "true" : "false"}>
            <div className="accordion-inner">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const hint = aiHintDraft.trim();
                  setShowAiBox(false);
                  onQuickGenerate(hint);
                }}
                className="mb-3 flex flex-wrap items-center gap-2 rounded-md border border-emerald-400/50 bg-emerald-950/25 p-2 font-mono text-xs"
              >
                <Dices className="h-3.5 w-3.5 shrink-0 text-emerald-300" />
                <input
                  value={aiHintDraft}
                  onChange={(e) => setAiHintDraft(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Escape") setShowAiBox(false);
                  }}
                  placeholder="What kind of prompt do you want? (leave blank for random)..."
                  className="min-w-[220px] flex-1 rounded border border-arcade-border bg-arcade-deep px-2.5 py-1.5 text-xs text-white placeholder:text-slate-500 focus:border-emerald-400 focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={generating || running}
                  className="arcade-btn inline-flex items-center gap-1 rounded bg-emerald-400 px-3 py-1.5 text-[11px] font-bold text-slate-950 hover:bg-emerald-300 disabled:opacity-50"
                >
                  <Sparkles className="h-3 w-3" />
                  {aiHintDraft.trim() ? "GENERATE" : "RANDOM"}
                </button>
                <button
                  type="button"
                  onClick={() => setShowAiBox(false)}
                  className="rounded border border-arcade-border bg-arcade-deep px-2 py-1.5 text-[11px] text-slate-400 hover:text-white"
                  title="Close"
                >
                  ✕
                </button>
              </form>
            </div>
          </div>
        )}

        <div className="relative">
          <textarea
            value={promptText}
            onChange={(e) => onPromptChange(e.target.value)}
            rows={3}
            className={`w-full rounded-md border bg-arcade-deep px-3 py-2 font-mono text-xs text-white focus:outline-none ${
              charOver ? "border-arcade-fail" : "border-arcade-border focus:border-arcade-orange"
            }`}
            placeholder="Enter prompt text (with optional bulbul:v4-pro emotion/sound tags)..."
          />
          <div className="mt-1 flex flex-wrap items-center justify-between gap-2 font-mono text-[10px]">
            <span className={charOver ? "font-bold text-red-400" : "text-slate-400"}>
              {promptText.length} / {maxChars} chars (tags included on bulbul:v4-pro)
            </span>
            {invariants && invariants.length > 0 && (
              <span className="text-arcade-cyan">
                Invariants: {invariants.join(" · ")}
              </span>
            )}
          </div>
        </div>

        {extraControls && <div className="mt-3">{extraControls}</div>}
      </div>

      {/* Blind Voting Banner */}
      {battle && blindHidden && leftSide && rightSide && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-purple-400/60 bg-purple-950/30 p-3">
          <div className="flex items-center gap-2 font-mono text-xs text-purple-200">
            <Scale className="h-4 w-4" />
            Listen blindly to Challenger A and Challenger B, then vote to reveal!
          </div>
          <div className="flex gap-2 font-mono text-xs">
            <button
              type="button"
              onClick={() => onVote(leftSide.side)}
              className="rounded border border-purple-300/60 bg-purple-500/20 px-3 py-1 font-bold text-purple-100 hover:bg-purple-500/40"
            >
              PICK A
            </button>
            <button
              type="button"
              onClick={() => onVote("tie")}
              className="rounded border border-slate-500 bg-slate-800 px-3 py-1 font-bold text-slate-200 hover:bg-slate-700"
            >
              TIE
            </button>
            <button
              type="button"
              onClick={() => onVote(rightSide.side)}
              className="rounded border border-purple-300/60 bg-purple-500/20 px-3 py-1 font-bold text-purple-100 hover:bg-purple-500/40"
            >
              PICK B
            </button>
            <button
              type="button"
              onClick={() => onVote("both_fail")}
              className="rounded border border-red-400/70 bg-red-500/20 px-3 py-1 font-bold text-red-200 hover:bg-red-500/40"
            >
              BOTH FAIL
            </button>
          </div>
        </div>
      )}

      {/* Split Screen Cards */}
      {running ? (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
          {[
            { label: "Baseline (Public)", model: "bulbul:v4-flash", color: "#38BDF8", border: "border-arcade-cyan/50 arcade-glow-cyan" },
            { label: "Challenger (Beta)", model: "bulbul:v4-pro", color: "#FF6B2B", border: "border-arcade-orange/60 arcade-glow-orange" },
          ].map((card) => (
            <div key={card.label} className={`flex flex-col gap-3 rounded-lg border bg-arcade-card p-4 ${card.border}`}>
              <div className="flex items-center justify-between">
                <div>
                  <div className="font-mono text-[10px] uppercase tracking-wider text-slate-400">
                    {blindMode ? "Identity Hidden" : card.label}
                  </div>
                  <div className="font-mono text-sm font-bold" style={{ color: blindMode ? "#94a3b8" : card.color }}>
                    {blindMode ? "CHALLENGER" : card.model}
                  </div>
                </div>
                <span className="animate-pulse rounded border border-arcade-border bg-arcade-deep px-2 py-0.5 font-mono text-[10px] font-bold text-slate-200">
                  SYNTHESIZING...
                </span>
              </div>

              <div className="anim-sheen flex h-[74px] items-center justify-center rounded-md border border-arcade-border bg-arcade-deep px-4">
                <LoadingWave
                  color={blindMode ? "#94a3b8" : card.color}
                  bars={32}
                  heightClass="h-11"
                />
              </div>

              <div className="flex items-center justify-between font-mono text-[10px] text-slate-400">
                <span>Generating audio · Running Saaras v4 STT · Prism judging</span>
                <span className="animate-pulse" style={{ color: blindMode ? "#94a3b8" : card.color }}>● LIVE</span>
              </div>
            </div>
          ))}
        </div>
      ) : battle && leftSide && rightSide ? (
        <>
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            {renderCard(leftSide, "CHALLENGER A", leftSide.side === "beta")}
            {renderCard(rightSide, "CHALLENGER B", rightSide.side === "beta")}
          </div>

          {/* Prism Judge Verdict Strip */}
          {!blindHidden && prismWinner && (
            <div className="rounded-lg border border-arcade-border bg-arcade-card p-3.5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-arcade-orange" />
                  <span className="font-mono text-xs font-bold text-white">
                    PRISM VERDICT:{" "}
                    <span className="text-arcade-orange">{prismWinner.choice}</span>{" "}
                    <span className="text-slate-300">({prismTopProb.toFixed(1)}% calibrated prob)</span>
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-2 font-mono text-[10px]">
                  {Object.entries(prismWinner.probabilities).map(([k, v]) => (
                    <span key={k} className="rounded border border-arcade-border bg-arcade-deep px-2 py-0.5 text-slate-300">
                      {k}: {(v * 100).toFixed(0)}%
                    </span>
                  ))}
                  {battle.blind_human_vote && (
                    <span className="rounded bg-purple-500/20 px-2 py-0.5 font-bold text-purple-200">
                      HUMAN VOTE: {battle.blind_human_vote.toUpperCase()}
                    </span>
                  )}
                </div>
              </div>
              <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-900">
                <div
                  className="h-full bg-gradient-to-r from-arcade-cyan via-amber-400 to-arcade-orange transition-all"
                  style={{ width: `${Math.max(4, prismTopProb)}%` }}
                />
              </div>

              {(prismImprov || basePrismImprov) && (
                <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {[
                    { label: "BASELINE", data: basePrismImprov, prob: basePrismImprovProb, sideObj: battle.baseline },
                    { label: "BETA (v4-pro)", data: prismImprov, prob: prismImprovProb, sideObj: battle.beta },
                  ].map(({ label, data, prob, sideObj }) => {
                    const failedStt = (sideObj.stt.http_status ?? 200) >= 400 || !sideObj.stt.transcript.trim();
                    if (failedStt) {
                      return (
                        <div
                          key={label}
                          className="rounded-md border border-amber-400/50 bg-amber-500/10 px-2.5 py-2 font-mono text-[11px] text-amber-200"
                        >
                          {label} IMPROV: <b>NOT EVALUABLE</b> (STT HTTP {sideObj.stt.http_status ?? "err"}
                          {sideObj.dsp.duration_sec > 30 ? ` · ${sideObj.dsp.duration_sec.toFixed(1)}s > 30s limit` : ""})
                        </div>
                      );
                    }
                    if (!data) {
                      return (
                        <div
                          key={label}
                          className="rounded-md border border-arcade-border bg-arcade-deep px-2.5 py-2 font-mono text-[10px] text-slate-400"
                        >
                          {label} IMPROV: re-run battle to evaluate with Prism
                        </div>
                      );
                    }
                    const lowConf = prob < 50;
                    const cls = lowConf
                      ? "border-slate-500/50 bg-slate-800/40 text-slate-200"
                      : data.choice === "GOOD_IMPROVISATION" || data.choice === "EXACT_MATCH"
                      ? "border-emerald-400/60 bg-emerald-500/15 text-emerald-200"
                      : data.choice === "MINOR_DRIFT"
                      ? "border-amber-400/50 bg-amber-500/10 text-amber-200"
                      : "border-red-400/50 bg-red-500/10 text-red-200";
                    return (
                      <div key={label} className={`flex flex-wrap items-center justify-between gap-2 rounded-md border px-2.5 py-2 font-mono text-[11px] ${cls}`}>
                        <span>
                          {label} IMPROV:{" "}
                          <b className="font-bold">
                            {lowConf
                              ? `UNCERTAIN (${data.choice.replace(/_/g, " ")})`
                              : data.choice === "GOOD_IMPROVISATION"
                              ? "GOOD IMPROVISATION ✓"
                              : data.choice === "EXACT_MATCH"
                              ? "EXACT MATCH ✓"
                              : data.choice.replace(/_/g, " ")}
                          </b>{" "}
                          <span className="opacity-80">({prob.toFixed(1)}%)</span>
                        </span>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* Inline Human Vote + Persistent Comment Box */}
          {!blindHidden && (
            <div className="rounded-lg border border-arcade-border bg-arcade-card p-3.5">
              <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-mono text-xs font-bold text-slate-200">
                  <MessageSquare className="h-4 w-4 text-arcade-cyan" />
                  YOUR VERDICT &amp; LISTENING NOTES
                </div>
                <div className="flex flex-wrap gap-1.5 font-mono text-[10px]">
                  {(
                    [
                      { k: "beta", label: "BETA WINS", active: "bg-arcade-orange text-slate-950 font-bold" },
                      { k: "baseline", label: "BASELINE WINS", active: "bg-arcade-cyan text-slate-950 font-bold" },
                      { k: "tie", label: "TIE", active: "bg-slate-200 text-slate-950 font-bold" },
                      { k: "both_fail", label: "BOTH FAIL", active: "bg-red-500 text-white font-bold" },
                    ] as const
                  ).map((btn) => (
                    <button
                      key={btn.k}
                      type="button"
                      onClick={() => onVote(btn.k)}
                      className={`rounded border px-2.5 py-1 transition ${
                        battle.blind_human_vote === btn.k
                          ? `${btn.active} border-transparent`
                          : "border-arcade-border bg-arcade-deep text-slate-300 hover:border-slate-500"
                      }`}
                    >
                      {btn.label}
                    </button>
                  ))}
                </div>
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
                  placeholder="Jot what you heard on this run (prosody, whisper fade, garbled words, latency)... Ctrl+Enter to save"
                  className="flex-1 rounded-md border border-arcade-border bg-arcade-deep px-3 py-2 text-xs text-white placeholder:text-slate-500 focus:border-arcade-cyan focus:outline-none"
                />
                <button
                  type="button"
                  onClick={handleSaveNote}
                  disabled={savingNote}
                  className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-md border border-arcade-cyan/70 bg-arcade-cyan/15 px-3.5 py-2 font-mono text-xs font-bold text-arcade-cyan transition hover:bg-arcade-cyan/25 disabled:opacity-50 sm:w-32"
                >
                  <Save className="h-3.5 w-3.5" />
                  {savingNote ? "SAVING..." : noteSaved ? "SAVED ✓" : "SAVE NOTE"}
                </button>
              </div>
            </div>
          )}

          <XRayDrawer battle={battle} blindHidden={blindHidden} />
        </>
      ) : (
        <div className="rounded-lg border border-dashed border-arcade-border bg-arcade-card/40 p-10 text-center">
          <p className="font-mono text-xs text-slate-400">
            Click <span className="font-bold text-arcade-orange">RUN BATTLE</span> to execute{" "}
            <code className="text-arcade-cyan">bulbul:v4-pro</code> vs baseline +{" "}
            <code className="text-arcade-cyan">saaras:v4</code> round-trip +{" "}
            <code className="text-arcade-cyan">sarvam-prism</code> judging.
          </p>
        </div>
      )}
    </div>
  );
}
