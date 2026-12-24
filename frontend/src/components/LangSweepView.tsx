import { useState } from "react";
import { AlertTriangle, ChevronDown, Dices, Globe, MessageSquare, Play, Save, Sparkles, Trash2 } from "lucide-react";
import type { LangSweepItem, LangSweepResponse, LangSweepResult } from "../types";
import { LoadingWave } from "./LoadingWave";
import { WaveformPlayer } from "./WaveformPlayer";

interface Props {
  data: LangSweepResponse | null;
  runningCode: string | null; // active language_code | null
  runningAll: boolean;
  aiDraftingCode?: string | null;
  clearingCode?: string | null;
  generatingPrompts?: boolean;
  applyingPreset?: boolean;
  sttMode?: "verbatim" | "transcribe" | "codemix";
  onSttModeChange?: (mode: "verbatim" | "transcribe" | "codemix") => void;
  aiLabel?: string;
  onRunAll: () => void;
  onRunOne: (languageCode: string) => void;
  onSaveComment: (languageCode: string, comment: string) => Promise<void>;
  onClearAudio?: (languageCode: string) => Promise<void>;
  onAiLogError?: (languageCode: string) => Promise<void>;
  onSelectPreset?: (presetId: string) => Promise<void>;
  onGeneratePrompts?: (customHint: string) => Promise<void>;
}

function hasSweepError(r: LangSweepResult): boolean {
  return (
    r.beta.http_status >= 400 ||
    r.baseline.http_status >= 400 ||
    r.beta.verdict.status !== "PASS" ||
    r.baseline.verdict.status === "FAIL" ||
    r.beta.text_eval.wer > 0.25 ||
    r.baseline.text_eval.wer > 0.25 ||
    r.beta.text_eval.entity_survival_rate < 1 ||
    r.baseline.text_eval.entity_survival_rate < 1 ||
    r.winner === "both_fail"
  );
}

function werTone(wer: number): string {
  const pct = wer * 100;
  if (pct <= 12) return "bg-emerald-500/20 text-emerald-300 border-emerald-400/40";
  if (pct <= 35) return "bg-amber-500/20 text-amber-200 border-amber-400/40";
  return "bg-red-500/20 text-red-300 border-red-400/40";
}

export function LangSweepView({
  data,
  runningCode,
  runningAll,
  aiDraftingCode = null,
  clearingCode = null,
  generatingPrompts = false,
  applyingPreset = false,
  sttMode = "verbatim",
  onSttModeChange,
  aiLabel = "AI: sarvam-105b-conversations",
  onRunAll,
  onRunOne,
  onSaveComment,
  onClearAudio,
  onAiLogError,
  onSelectPreset,
  onGeneratePrompts,
}: Props) {
  const [expanded, setExpanded] = useState<string | null>(null);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [savingCode, setSavingCode] = useState<string | null>(null);
  const [savedCode, setSavedCode] = useState<string | null>(null);
  const [confirmClearCode, setConfirmClearCode] = useState<string | null>(null);
  const [showAiBox, setShowAiBox] = useState(false);
  const [aiHintDraft, setAiHintDraft] = useState("");

  const items = data?.languages ?? [];
  const tested = items.filter((l) => l.result !== null);

  const betaWers = tested.map((l) => (l.result?.beta.text_eval.wer ?? 0) * 100);
  const baseWers = tested.map((l) => (l.result?.baseline.text_eval.wer ?? 0) * 100);
  const betaTtfas = tested.map((l) => l.result?.beta.dsp.ttfa_ms ?? 0);
  const baseTtfas = tested.map((l) => l.result?.baseline.dsp.ttfa_ms ?? 0);
  const betaWins = tested.filter((l) => l.result?.winner === "beta").length;

  const mean = (arr: number[]) => (arr.length ? arr.reduce((a, b) => a + b, 0) / arr.length : null);
  const bWerAvg = mean(betaWers);
  const sWerAvg = mean(baseWers);
  const bTtfaAvg = mean(betaTtfas);
  const sTtfaAvg = mean(baseTtfas);

  const toggleExpand = (item: LangSweepItem) => {
    const code = item.language_code;
    if (expanded === code) {
      setExpanded(null);
    } else {
      setExpanded(code);
      if (drafts[code] === undefined) {
        setDrafts((prev) => ({ ...prev, [code]: item.result?.user_comment || "" }));
      }
    }
  };

  const handleSave = async (code: string) => {
    setSavingCode(code);
    try {
      await onSaveComment(code, drafts[code] ?? "");
      setSavedCode(code);
      setTimeout(() => setSavedCode(null), 2000);
    } finally {
      setSavingCode(null);
    }
  };

  return (
    <div className="flex flex-col gap-4">
      {/* Header Card */}
      <div className="rounded-lg border border-arcade-border bg-arcade-card p-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="inline-flex items-center gap-2 font-pixel text-xs text-white sm:text-sm">
              <Globe className="h-4 w-4 text-arcade-cyan" />
              11-LANGUAGE SWEEP (INCL. od-IN)
            </h2>
            <p className="mt-1 text-xs text-slate-400">
              Benchmarks <code className="text-arcade-orange">{data?.beta_model ?? "bulbul:v4-pro"}</code> vs{" "}
              <code className="text-arcade-cyan">{data?.baseline_model ?? "bulbul:v4-flash"}</code> across all 11 supported Indian languages using{" "}
              <code className="text-slate-200">saaras:v4</code> (<code className="text-emerald-300">{sttMode}</code>). Runs sequentially (2 in-flight max) to avoid 429 rate limits.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {onSttModeChange && (
              <select
                value={sttMode}
                disabled={runningAll || runningCode !== null}
                onChange={(e) => onSttModeChange(e.target.value as "verbatim" | "transcribe" | "codemix")}
                className="rounded-md border border-arcade-border bg-arcade-deep px-2.5 py-2 font-mono text-[11px] text-emerald-300 focus:border-emerald-400 focus:outline-none disabled:opacity-50"
                title="Saaras v4 transcription mode: verbatim catches literal glitches & leaked tags; codemix/transcribe normalize formatting"
              >
                <option value="verbatim">STT: verbatim</option>
                <option value="codemix">STT: codemix</option>
                <option value="transcribe">STT: transcribe</option>
              </select>
            )}
            {onSelectPreset && data?.presets && data.presets.length > 0 && (
              <select
                value={data.active_preset && data.active_preset !== "ai_custom" && data.active_preset !== "custom" ? data.active_preset : ""}
                disabled={applyingPreset || generatingPrompts || runningAll || runningCode !== null}
                onChange={(e) => {
                  if (e.target.value) onSelectPreset(e.target.value);
                }}
                className="rounded-md border border-arcade-border bg-arcade-deep px-2.5 py-2 font-mono text-[11px] text-white focus:border-arcade-cyan focus:outline-none disabled:opacity-50"
                title="Select a built-in 11-language prompt preset"
              >
                {(data.active_preset === "ai_custom" || data.active_preset === "custom") && (
                  <option value="">✨ Active: AI Custom</option>
                )}
                {data.presets.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.label}
                  </option>
                ))}
              </select>
            )}

            {onGeneratePrompts && (
              <button
                type="button"
                disabled={generatingPrompts || applyingPreset || runningAll || runningCode !== null}
                onClick={() => setShowAiBox((v) => !v)}
                className={`arcade-btn inline-flex items-center gap-1.5 rounded-md border px-3 py-2 font-mono text-xs font-bold disabled:opacity-50 ${
                  showAiBox
                    ? "border-emerald-400 bg-emerald-500/30 text-emerald-100"
                    : "border-emerald-400/60 bg-emerald-500/15 text-emerald-200 hover:bg-emerald-500/25"
                }`}
              >
                <Dices className={`h-3.5 w-3.5 ${generatingPrompts ? "animate-pulse" : ""}`} />
                {generatingPrompts ? "GEN 11..." : aiLabel}
              </button>
            )}

            <button
              type="button"
              disabled={runningCode !== null || runningAll || generatingPrompts}
              onClick={onRunAll}
              className="arcade-btn inline-flex items-center gap-1.5 rounded-md bg-arcade-orange px-4 py-2 font-mono text-xs font-bold text-slate-950 hover:bg-orange-400 disabled:opacity-50 arcade-glow-orange"
            >
              <Play className={`h-3.5 w-3.5 fill-current ${runningAll ? "animate-pulse" : ""}`} />
              {runningAll
                ? `SWEEPING ${runningCode || "..."} (${tested.length}/${items.length || 11})`
                : `RUN ALL 11 (${tested.length}/${items.length || 11} DONE)`}
            </button>
          </div>
        </div>

        {/* Inline AI Prompt Instruction Box for ALL 11 languages */}
        {onGeneratePrompts && (
          <div className="accordion-panel" data-open={showAiBox ? "true" : "false"}>
            <div className="accordion-inner">
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  const hint = aiHintDraft.trim();
                  setShowAiBox(false);
                  await onGeneratePrompts(hint);
                }}
                className="mt-3 flex flex-wrap items-center gap-2 rounded-md border border-emerald-400/50 bg-emerald-950/25 p-2 font-mono text-xs"
              >
                <Dices className="h-3.5 w-3.5 shrink-0 text-emerald-300" />
                <input
                  value={aiHintDraft}
                  onChange={(e) => setAiHintDraft(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Escape") setShowAiBox(false);
                  }}
                  placeholder="Describe prompt for all 11 languages (leave blank for random)..."
                  className="min-w-[240px] flex-1 rounded border border-arcade-border bg-arcade-deep px-2.5 py-1.5 text-xs text-white placeholder:text-slate-500 focus:border-emerald-400 focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={generatingPrompts}
                  className="arcade-btn inline-flex items-center gap-1 rounded bg-emerald-400 px-3 py-1.5 text-[11px] font-bold text-slate-950 hover:bg-emerald-300 disabled:opacity-50"
                >
                  <Sparkles className="h-3 w-3" />
                  {aiHintDraft.trim() ? "GENERATE ALL 11" : "RANDOM ALL 11"}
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

        {/* Live Animated Sweep Progress Bar */}
        <div className="mt-3 h-2 w-full overflow-hidden rounded-full border border-arcade-border bg-slate-950">
          <div
            className={`h-full rounded-full bg-gradient-to-r from-arcade-cyan via-emerald-400 to-arcade-orange transition-[width] duration-700 ease-out ${
              runningAll || runningCode ? "anim-progress-bar" : ""
            }`}
            style={{ width: `${Math.round((tested.length / Math.max(items.length, 1)) * 100)}%` }}
          />
        </div>

        {/* Summary KPI Strip */}
        <div className="mt-4 grid grid-cols-2 gap-2 font-mono text-xs sm:grid-cols-5">
          <div className="rounded border border-arcade-border bg-arcade-deep p-2.5">
            <div className="text-[10px] text-slate-400">TESTED</div>
            <div className="mt-0.5 text-sm font-bold text-white">{tested.length} / {items.length || 11}</div>
          </div>
          <div className="rounded border border-arcade-border bg-arcade-deep p-2.5">
            <div className="text-[10px] text-arcade-orange">PRO MEAN WER</div>
            <div className="mt-0.5 text-sm font-bold text-white">
              {bWerAvg !== null ? `${bWerAvg.toFixed(1)}%` : "—"}
            </div>
          </div>
          <div className="rounded border border-arcade-border bg-arcade-deep p-2.5">
            <div className="text-[10px] text-arcade-cyan">BASE MEAN WER</div>
            <div className="mt-0.5 text-sm font-bold text-white">
              {sWerAvg !== null ? `${sWerAvg.toFixed(1)}%` : "—"}
            </div>
          </div>
          <div className="rounded border border-arcade-border bg-arcade-deep p-2.5">
            <div className="text-[10px] text-slate-400">MEAN TTFA (PRO / BASE)</div>
            <div className="mt-0.5 text-xs font-bold text-white">
              {bTtfaAvg !== null ? `${Math.round(bTtfaAvg)}ms` : "—"} / {sTtfaAvg !== null ? `${Math.round(sTtfaAvg)}ms` : "—"}
            </div>
          </div>
          <div className="rounded border border-arcade-border bg-arcade-deep p-2.5">
            <div className="text-[10px] text-slate-400">PRO AUTO WINS</div>
            <div className="mt-0.5 text-sm font-bold text-emerald-300">
              {tested.length ? `${betaWins} / ${tested.length}` : "—"}
            </div>
          </div>
        </div>
      </div>

      {/* Top Live Sweep Banner (always visible during sweep) */}
      {(runningAll || runningCode) && (
        <div className="flex flex-col items-center justify-center rounded-lg border border-arcade-orange/50 bg-arcade-card p-5 arcade-glow-orange anim-sheen">
          <LoadingWave
            dual
            bars={28}
            heightClass="h-10"
            label={`SWEEPING ${runningCode || "..."} (${tested.length}/${items.length || 11} COMPLETE) · PRO VS BASELINE + SAARAS V4...`}
          />
        </div>
      )}

      {/* Heatmap Rows — zero-flicker locked height + GPU accordion */}
      <div className="flex flex-col gap-2">
        {items.map((item) => {
          const r = item.result;
          const isRowRunning = runningCode === item.language_code;
          const isOpen = expanded === item.language_code;
          const draftVal = drafts[item.language_code] ?? r?.user_comment ?? "";

          return (
            <div
              key={item.language_code}
              className={`rounded-lg border bg-arcade-card transition-[border-color,box-shadow] duration-300 ease-out ${
                isRowRunning
                  ? "anim-sheen border-arcade-orange arcade-glow-orange"
                  : isOpen
                  ? "border-arcade-cyan/70"
                  : "border-arcade-border hover:border-slate-500"
              }`}
            >
              <div className="grid min-h-[54px] grid-cols-1 items-center gap-2 px-3.5 py-2.5 sm:grid-cols-[190px_1fr_1fr_auto]">
                {/* Language Info */}
                <button
                  type="button"
                  onClick={() => r && toggleExpand(item)}
                  className={`flex items-center gap-2 text-left ${r ? "cursor-pointer" : "cursor-default"}`}
                >
                  <span
                    className={`w-12 rounded border px-1.5 py-0.5 text-center font-mono text-[10px] font-bold transition-colors duration-200 ${
                      isRowRunning
                        ? "border-arcade-orange bg-arcade-orange/20 text-arcade-orange"
                        : "border-arcade-border bg-arcade-deep text-arcade-cyan"
                    }`}
                  >
                    {item.language_code}
                  </span>
                  <div>
                    <div className="text-xs font-bold text-white">{item.name}</div>
                    <div className="text-[11px] text-slate-400">{item.native_name}</div>
                  </div>
                </button>

                {/* Baseline Cell (fixed height so zero layout jump) */}
                <div className="flex min-h-[26px] flex-wrap items-center gap-1.5 font-mono text-[10px]">
                  {isRowRunning ? (
                    <div className="flex items-center gap-2 text-arcade-cyan">
                      <LoadingWave color="#38BDF8" bars={10} compact />
                      <span>Synthesizing...</span>
                    </div>
                  ) : r ? (
                    <>
                      <span className="text-slate-500">BASE</span>
                      <span className={`rounded border px-1.5 py-0.5 font-bold transition-colors duration-300 ${werTone(r.baseline.text_eval.wer)}`}>
                        WER {(r.baseline.text_eval.wer * 100).toFixed(0)}%
                      </span>
                      <span className="rounded bg-arcade-deep px-1.5 py-0.5 text-slate-300">
                        {Math.round(r.baseline.dsp.ttfa_ms)}ms
                      </span>
                      <span className="rounded bg-arcade-deep px-1.5 py-0.5 text-slate-300">
                        ENT {Math.round(r.baseline.text_eval.entity_survival_rate * 100)}%
                      </span>
                    </>
                  ) : (
                    <span className="text-slate-500">Baseline: not run yet</span>
                  )}
                </div>

                {/* Beta Cell (fixed height so zero layout jump) */}
                <div className="flex min-h-[26px] flex-wrap items-center gap-1.5 font-mono text-[10px]">
                  {isRowRunning ? (
                    <div className="flex items-center gap-2 text-arcade-orange">
                      <LoadingWave color="#FF6B2B" bars={10} compact />
                      <span>Scoring + STT...</span>
                    </div>
                  ) : r ? (
                    <>
                      <span className="text-arcade-orange">PRO</span>
                      <span className={`rounded border px-1.5 py-0.5 font-bold transition-colors duration-300 ${werTone(r.beta.text_eval.wer)}`}>
                        WER {(r.beta.text_eval.wer * 100).toFixed(0)}%
                      </span>
                      <span className="rounded bg-arcade-deep px-1.5 py-0.5 text-slate-300">
                        {Math.round(r.beta.dsp.ttfa_ms)}ms
                      </span>
                      <span className="rounded bg-arcade-deep px-1.5 py-0.5 text-slate-300">
                        ENT {Math.round(r.beta.text_eval.entity_survival_rate * 100)}%
                      </span>
                      {r.winner === "beta" && (
                        <span className="rounded bg-emerald-500/20 px-1.5 py-0.5 font-bold text-emerald-300">WIN</span>
                      )}
                      {r.beta.http_status >= 400 && (
                        <span className="rounded bg-red-500/20 px-1.5 py-0.5 font-bold text-red-300">
                          HTTP {r.beta.http_status}
                        </span>
                      )}
                    </>
                  ) : (
                    <span className="text-slate-500">Pro speaker: {item.beta_speaker}</span>
                  )}
                </div>

                {/* Actions */}
                <div className="flex items-center justify-end gap-1.5">
                  {r && hasSweepError(r) && onAiLogError && (
                    <button
                      type="button"
                      disabled={aiDraftingCode !== null}
                      onClick={() => onAiLogError(item.language_code)}
                      title="Analyze this language error with Sarvam AI and open pre-filled bug ticket"
                      className="arcade-btn inline-flex items-center gap-1 rounded border border-red-400/60 bg-red-500/15 px-2 py-1 font-mono text-[10px] font-bold text-red-200 hover:bg-red-500/25 disabled:opacity-50"
                    >
                      <Sparkles className={`h-3 w-3 ${aiDraftingCode === item.language_code ? "animate-pulse" : ""}`} />
                      {aiDraftingCode === item.language_code ? "AI..." : "AI LOG"}
                    </button>
                  )}
                  <button
                    type="button"
                    disabled={runningCode !== null || runningAll}
                    onClick={() => onRunOne(item.language_code)}
                    className="arcade-btn min-w-[60px] rounded border border-arcade-orange/60 bg-arcade-orange/15 px-2.5 py-1 font-mono text-[10px] font-bold text-orange-200 hover:bg-arcade-orange/25 disabled:opacity-50"
                  >
                    {isRowRunning ? "LIVE..." : r ? "RE-RUN" : "RUN"}
                  </button>
                  {r && (
                    <button
                      type="button"
                      onClick={() => toggleExpand(item)}
                      className="rounded border border-arcade-border bg-arcade-deep p-1 text-slate-300 transition-colors duration-150 hover:text-white"
                      title="Listen & compare"
                    >
                      <ChevronDown className={`h-3.5 w-3.5 transition-transform duration-300 ${isOpen ? "rotate-180" : ""}`} />
                    </button>
                  )}
                </div>
              </div>

              {/* Smooth GPU Accordion Drawer (zero unmount flicker) */}
              {r && (
                <div className="accordion-panel" data-open={isOpen ? "true" : "false"}>
                  <div className="accordion-inner">
                    <div className="border-t border-arcade-border bg-arcade-deep/60 p-3.5">
                  <div className="mb-3 rounded border border-arcade-border bg-arcade-bg px-3 py-2 font-mono text-xs text-slate-200">
                    <div>
                      <span className="mr-2 text-[10px] text-slate-400">LAST RUN ({item.language_code}):</span>
                      {r.input_text}
                    </div>
                    {item.active_text && item.active_text !== r.input_text && (
                      <div className="mt-1.5 border-t border-arcade-border/60 pt-1.5 text-emerald-200">
                        <span className="mr-2 rounded bg-emerald-500/20 px-1.5 py-0.5 text-[9px] font-bold text-emerald-300">
                          NEXT RUN ({item.active_preset === "ai_custom" ? "AI CUSTOM" : item.active_preset || "PRESET"})
                        </span>
                        {item.active_text}
                      </div>
                    )}
                  </div>

                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                    <div className="rounded border border-arcade-cyan/40 bg-arcade-card p-3">
                      <div className="mb-1.5 font-mono text-[10px] font-bold text-arcade-cyan">
                        BASELINE · {r.baseline.model} ({item.baseline_speaker})
                      </div>
                      <WaveformPlayer
                        audioUrl={r.baseline.audio_url}
                        peaks={r.baseline.dsp.waveform_peaks}
                        anomalies={r.baseline.dsp.anomaly_markers}
                        accentColor="#38BDF8"
                        compact
                        label={`${r.baseline.dsp.duration_sec.toFixed(2)}s · ${r.baseline.dsp.peak_dbfs.toFixed(1)}dB`}
                      />
                      <p className="mt-2 text-xs text-slate-300">
                        {r.baseline.stt.transcript || "(empty transcript)"}
                      </p>
                    </div>

                    <div className="rounded border border-arcade-orange/50 bg-arcade-card p-3">
                      <div className="mb-1.5 font-mono text-[10px] font-bold text-arcade-orange">
                        BETA · {r.beta.model} ({item.beta_speaker})
                      </div>
                      <WaveformPlayer
                        audioUrl={r.beta.audio_url}
                        peaks={r.beta.dsp.waveform_peaks}
                        anomalies={r.beta.dsp.anomaly_markers}
                        accentColor="#FF6B2B"
                        compact
                        label={`${r.beta.dsp.duration_sec.toFixed(2)}s · ${r.beta.dsp.peak_dbfs.toFixed(1)}dB`}
                      />
                      <p className="mt-2 text-xs text-slate-300">
                        {r.beta.stt.transcript || "(empty transcript)"}
                      </p>
                    </div>
                  </div>

                  <div className="mt-3 flex flex-col gap-2 sm:flex-row">
                    <div className="flex flex-1 items-center gap-2 rounded border border-arcade-border bg-arcade-card px-2.5 py-1.5">
                      <MessageSquare className="h-3.5 w-3.5 shrink-0 text-arcade-cyan" />
                      <input
                        value={draftVal}
                        onChange={(e) => setDrafts((prev) => ({ ...prev, [item.language_code]: e.target.value }))}
                        placeholder={`Listening note for ${item.name} (${item.language_code})...`}
                        className="w-full bg-transparent text-xs text-white placeholder:text-slate-500 focus:outline-none"
                      />
                    </div>
                    <button
                      type="button"
                      disabled={savingCode === item.language_code}
                      onClick={() => handleSave(item.language_code)}
                      className="arcade-btn inline-flex items-center justify-center gap-1 rounded border border-arcade-cyan/70 bg-arcade-cyan/15 px-3 py-1.5 font-mono text-[11px] font-bold text-arcade-cyan hover:bg-arcade-cyan/25 disabled:opacity-50"
                    >
                      <Save className="h-3 w-3" />
                      {savingCode === item.language_code
                        ? "SAVING..."
                        : savedCode === item.language_code
                        ? "SAVED ✓"
                        : "SAVE NOTE"}
                    </button>
                    {onClearAudio && (r.audio_available || r.baseline.audio_url || r.beta.audio_url) && (
                      <button
                        type="button"
                        disabled={clearingCode === item.language_code || isRowRunning}
                        onClick={async () => {
                          if (confirmClearCode !== item.language_code) {
                            setConfirmClearCode(item.language_code);
                            setTimeout(() => setConfirmClearCode((cur) => (cur === item.language_code ? null : cur)), 4000);
                            return;
                          }
                          setConfirmClearCode(null);
                          await onClearAudio(item.language_code);
                        }}
                        title="Delete cached WAV files for BOTH Baseline and Beta variants of this language"
                        className={`arcade-btn inline-flex items-center justify-center gap-1 rounded border px-3 py-1.5 font-mono text-[11px] font-bold disabled:opacity-50 ${
                          confirmClearCode === item.language_code
                            ? "border-red-400 bg-red-500/25 text-red-200 animate-pulse"
                            : "border-arcade-border bg-arcade-card text-slate-300 hover:border-red-400/60 hover:text-red-300"
                        }`}
                      >
                        <Trash2 className="h-3 w-3" />
                        {clearingCode === item.language_code
                          ? "CLEARING..."
                          : confirmClearCode === item.language_code
                          ? "CONFIRM?"
                          : "CLEAR AUDIO"}
                      </button>
                    )}
                    {hasSweepError(r) && onAiLogError && (
                      <button
                        type="button"
                        disabled={aiDraftingCode !== null}
                        onClick={() => onAiLogError(item.language_code)}
                        className="arcade-btn inline-flex items-center justify-center gap-1 rounded border border-red-400/60 bg-red-500/15 px-3 py-1.5 font-mono text-[11px] font-bold text-red-200 hover:bg-red-500/25 disabled:opacity-50"
                      >
                        <Sparkles className={`h-3 w-3 ${aiDraftingCode === item.language_code ? "animate-pulse" : ""}`} />
                        {aiDraftingCode === item.language_code ? "ANALYZING..." : "LOG ERROR (SARVAM AI)"}
                      </button>
                    )}
                  </div>

                  {hasSweepError(r) && (
                    <div className="mt-2.5 flex flex-wrap items-center gap-2 rounded border border-amber-400/40 bg-amber-500/10 px-2.5 py-1.5 font-mono text-[10px] text-amber-200">
                      <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                      <span>
                        Detected flags — Pro:{" "}
                        {[
                          r.beta.http_status >= 400 ? `HTTP ${r.beta.http_status}` : null,
                          ...r.beta.verdict.anomaly_flags,
                        ]
                          .filter(Boolean)
                          .join(", ") || "none"}{" "}
                        · Base:{" "}
                        {[
                          r.baseline.http_status >= 400 ? `HTTP ${r.baseline.http_status}` : null,
                          ...r.baseline.verdict.anomaly_flags,
                        ]
                          .filter(Boolean)
                          .join(", ") || "none"}
                      </span>
                    </div>
                  )}
                    </div>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
