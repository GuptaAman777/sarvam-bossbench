import { useEffect, useState } from "react";
import { MessageSquare, Save, Zap } from "lucide-react";
import type { BurstRunResponse } from "../types";
import { LoadingWave } from "./LoadingWave";

interface Props {
  running: boolean;
  burst: BurstRunResponse | null;
  onRunBurst: (opts: { model_target: "beta" | "baseline"; concurrency: number; text: string; use_stream: boolean }) => void;
  onSaveComment: (comment: string) => Promise<void>;
}

export function BurstHeatmap({ running, burst, onRunBurst, onSaveComment }: Props) {
  const [target, setTarget] = useState<"beta" | "baseline">("beta");
  const [concurrency, setConcurrency] = useState<number>(5);
  const [useStream, setUseStream] = useState<boolean>(false);
  const [text, setText] = useState("हाँ।");
  const [commentDraft, setCommentDraft] = useState("");
  const [savingNote, setSavingNote] = useState(false);
  const [noteSaved, setNoteSaved] = useState(false);

  useEffect(() => {
    setCommentDraft(burst?.user_comment || "");
    setNoteSaved(false);
  }, [burst?.id, burst?.user_comment]);

  const handleSaveNote = async () => {
    if (!burst?.id) return;
    setSavingNote(true);
    try {
      await onSaveComment(commentDraft);
      setNoteSaved(true);
      setTimeout(() => setNoteSaved(false), 2000);
    } finally {
      setSavingNote(false);
    }
  };

  const maxLat = Math.max(100, ...(burst?.results.map((r) => r.total_latency_ms) ?? [100]));

  return (
    <div className="flex flex-col gap-3 rounded-lg border border-arcade-border bg-arcade-card p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-pixel text-[11px] text-white">CONCURRENCY BURST GAUNTLET</h3>
          <p className="mt-1 text-xs text-slate-400">
            Fire parallel requests via <code className="text-arcade-cyan">asyncio.gather</code> to measure p50/p95, HTTP status codes, and tail cutoffs.
          </p>
        </div>

        <button
          type="button"
          onClick={() => onRunBurst({ model_target: target, concurrency, text, use_stream: useStream })}
          disabled={running || !text.trim()}
          className="arcade-btn inline-flex items-center gap-1.5 rounded-md bg-arcade-cyan px-3.5 py-1.5 font-mono text-xs font-bold text-slate-950 hover:bg-sky-300 disabled:opacity-50"
        >
          <Zap className="h-3.5 w-3.5" />
          {running ? "FIRING..." : `FIRE ${concurrency}x BURST`}
        </button>
      </div>

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-4 font-mono text-xs">
        <select
          value={target}
          onChange={(e) => setTarget(e.target.value as "beta" | "baseline")}
          className="rounded border border-arcade-border bg-arcade-deep px-2.5 py-1.5 text-white"
        >
          <option value="beta">Target: Beta (bulbul:v4-pro)</option>
          <option value="baseline">Target: Baseline</option>
        </select>

        <select
          value={concurrency}
          onChange={(e) => setConcurrency(Number(e.target.value))}
          className="rounded border border-arcade-border bg-arcade-deep px-2.5 py-1.5 text-white"
        >
          <option value={3}>Concurrency: 3</option>
          <option value={5}>Concurrency: 5</option>
          <option value={8}>Concurrency: 8</option>
        </select>

        <label className="flex items-center gap-2 rounded border border-arcade-border bg-arcade-deep px-2.5 py-1.5 text-slate-300">
          <input
            type="checkbox"
            checked={useStream}
            onChange={(e) => setUseStream(e.target.checked)}
          />
          Use /stream
        </label>

        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          className="rounded border border-arcade-border bg-arcade-deep px-2.5 py-1.5 text-white"
          placeholder="Burst prompt"
        />
      </div>

      {running && (
        <div className="flex items-center justify-center rounded-md border border-arcade-cyan/50 bg-arcade-deep py-6 anim-sheen">
          <LoadingWave
            color="#38BDF8"
            bars={24}
            heightClass="h-10"
            label={`FIRING ${concurrency} CONCURRENT ${target.toUpperCase()} REQUESTS...`}
          />
        </div>
      )}

      {!running && burst && (
        <>
          <div className="grid grid-cols-2 gap-2 font-mono text-xs sm:grid-cols-5">
            <div className="rounded border border-arcade-border bg-arcade-deep p-2.5">
              <div className="text-[10px] text-slate-400">p50 LATENCY</div>
              <div className="text-sm font-bold text-white">{burst.p50_ms} ms</div>
            </div>
            <div className="rounded border border-arcade-border bg-arcade-deep p-2.5">
              <div className="text-[10px] text-slate-400">p95 LATENCY</div>
              <div className="text-sm font-bold text-arcade-orange">{burst.p95_ms} ms</div>
            </div>
            <div className="rounded border border-arcade-border bg-arcade-deep p-2.5">
              <div className="text-[10px] text-slate-400">ERROR RATE</div>
              <div className={`text-sm font-bold ${burst.error_rate > 0 ? "text-red-400" : "text-emerald-300"}`}>
                {(burst.error_rate * 100).toFixed(1)}%
              </div>
            </div>
            <div className="rounded border border-arcade-border bg-arcade-deep p-2.5">
              <div className="text-[10px] text-slate-400">CUTOFFS</div>
              <div className={`text-sm font-bold ${burst.cutoff_count > 0 ? "text-red-400" : "text-emerald-300"}`}>
                {burst.cutoff_count} / {burst.concurrency}
              </div>
            </div>
            <div className="rounded border border-arcade-border bg-arcade-deep p-2.5">
              <div className="text-[10px] text-slate-400">STATUSES</div>
              <div className="flex flex-wrap gap-1 pt-0.5">
                {Object.entries(burst.status_histogram).map(([code, cnt]) => (
                  <span
                    key={code}
                    className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                      code === "200" ? "bg-emerald-500/20 text-emerald-300" : "bg-red-500/20 text-red-300"
                    }`}
                  >
                    {code}×{cnt}
                  </span>
                ))}
              </div>
            </div>
          </div>

          <div className="flex flex-col gap-1.5 rounded-md border border-arcade-border bg-arcade-deep p-3">
            {burst.results.map((r) => (
              <div key={r.index} className="flex items-center gap-2 font-mono text-[11px]">
                <span className="w-8 text-slate-400">#{r.index}</span>
                <span
                  className={`w-12 rounded px-1 py-0.5 text-center text-[10px] font-bold ${
                    r.status_code === 200 ? "bg-emerald-500/20 text-emerald-300" : "bg-red-500/20 text-red-300"
                  }`}
                >
                  {r.status_code}
                </span>
                <div className="h-4 flex-1 overflow-hidden rounded bg-slate-900">
                  <div
                    className={`h-full transition-all ${r.abrupt_cutoff ? "bg-red-500" : "bg-arcade-orange"}`}
                    style={{ width: `${Math.max(5, Math.round((r.total_latency_ms / maxLat) * 100))}%` }}
                  />
                </div>
                <span className="w-20 text-right text-slate-200">{Math.round(r.total_latency_ms)}ms</span>
                <span className="w-16 text-right text-[10px] text-amber-300">
                  {r.abrupt_cutoff ? "CUTOFF" : r.cached ? "CACHE" : "OK"}
                </span>
              </div>
            ))}
          </div>

          <div className="rounded-md border border-arcade-border bg-arcade-deep p-3">
            <div className="mb-1.5 flex items-center gap-2 font-mono text-[11px] font-bold text-slate-300">
              <MessageSquare className="h-3.5 w-3.5 text-arcade-cyan" />
              BURST NOTES
            </div>
            <div className="flex flex-col gap-2 sm:flex-row">
              <textarea
                value={commentDraft}
                onChange={(e) => {
                  setCommentDraft(e.target.value);
                  setNoteSaved(false);
                }}
                rows={2}
                placeholder="Notes on 429 rate limits, latency spikes, or cutoffs..."
                className="flex-1 rounded border border-arcade-border bg-arcade-card px-2.5 py-1.5 text-xs text-white placeholder:text-slate-500 focus:border-arcade-cyan focus:outline-none"
              />
              <button
                type="button"
                onClick={handleSaveNote}
                disabled={savingNote}
                className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded border border-arcade-cyan/70 bg-arcade-cyan/15 px-3 py-1.5 font-mono text-xs font-bold text-arcade-cyan hover:bg-arcade-cyan/25 disabled:opacity-50 sm:w-28"
              >
                <Save className="h-3.5 w-3.5" />
                {savingNote ? "SAVING..." : noteSaved ? "SAVED ✓" : "SAVE NOTE"}
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
