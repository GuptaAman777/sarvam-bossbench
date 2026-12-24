import { useState } from "react";
import { Check, ChevronDown, ChevronUp, Copy, Terminal } from "lucide-react";
import type { BattleRunResponse } from "../types";

interface Props {
  battle: BattleRunResponse;
  blindHidden: boolean;
}

type Tab = "curl" | "request" | "headers" | "dsp";

export function XRayDrawer({ battle, blindHidden }: Props) {
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState<Tab>("curl");
  const [target, setTarget] = useState<"beta" | "baseline">("beta");
  const [copied, setCopied] = useState(false);

  if (blindHidden) {
    return (
      <div className="rounded-lg border border-arcade-border bg-arcade-card/70 px-4 py-2.5 font-mono text-xs text-slate-400">
        X-Ray Drawer locked while <span className="text-arcade-orange">Blind A/B Mode</span> is active. Cast your vote to reveal raw telemetry & cURL repros.
      </div>
    );
  }

  const side = target === "beta" ? battle.beta : battle.baseline;

  const copyCurl = async () => {
    try {
      await navigator.clipboard.writeText(side.repro_curl);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      // ignore
    }
  };

  return (
    <div className="overflow-hidden rounded-lg border border-arcade-border bg-arcade-card">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center justify-between px-4 py-2.5 text-left font-mono text-xs font-semibold text-slate-200 hover:bg-arcade-cardAlt"
      >
        <span className="inline-flex items-center gap-2">
          <Terminal className="h-4 w-4 text-arcade-cyan" />
          X-RAY TELEMETRY DRAWER · HTTP {side.http_status} · {side.cache_key.slice(0, 10)}
        </span>
        {open ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
      </button>

      {open && (
        <div className="border-t border-arcade-border p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex gap-1.5 font-mono text-xs">
              {(["curl", "request", "headers", "dsp"] as Tab[]).map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => setTab(t)}
                  className={`rounded px-2.5 py-1 uppercase transition ${
                    tab === t
                      ? "bg-arcade-cyan text-slate-950 font-bold"
                      : "bg-arcade-deep text-slate-400 hover:text-white"
                  }`}
                >
                  {t === "curl" ? "Sanitized cURL" : t === "request" ? "Raw Request" : t === "headers" ? "Headers & Meta" : "Full DSP Table"}
                </button>
              ))}
            </div>

            <div className="flex gap-1.5 font-mono text-xs">
              <button
                type="button"
                onClick={() => setTarget("beta")}
                className={`rounded px-2 py-1 ${target === "beta" ? "bg-arcade-orange font-bold text-slate-950" : "bg-arcade-deep text-slate-400"}`}
              >
                BETA
              </button>
              <button
                type="button"
                onClick={() => setTarget("baseline")}
                className={`rounded px-2 py-1 ${target === "baseline" ? "bg-arcade-cyan font-bold text-slate-950" : "bg-arcade-deep text-slate-400"}`}
              >
                BASELINE
              </button>
            </div>
          </div>

          {tab === "curl" && (
            <div className="relative">
              <button
                type="button"
                onClick={copyCurl}
                className="absolute right-2 top-2 inline-flex items-center gap-1 rounded border border-arcade-border bg-arcade-card px-2 py-1 font-mono text-[10px] text-slate-200 hover:border-arcade-cyan"
              >
                {copied ? <Check className="h-3 w-3 text-arcade-pass" /> : <Copy className="h-3 w-3" />}
                {copied ? "COPIED" : "COPY"}
              </button>
              <pre className="max-h-72 overflow-auto rounded-md border border-arcade-border bg-arcade-bg p-3 font-mono text-xs text-emerald-300">
                {side.repro_curl}
              </pre>
            </div>
          )}

          {tab === "request" && (
            <pre className="max-h-72 overflow-auto rounded-md border border-arcade-border bg-arcade-bg p-3 font-mono text-xs text-slate-200">
              {JSON.stringify(side.request_json, null, 2)}
            </pre>
          )}

          {tab === "headers" && (
            <pre className="max-h-72 overflow-auto rounded-md border border-arcade-border bg-arcade-bg p-3 font-mono text-xs text-sky-200">
              {JSON.stringify(
                {
                  http_status: side.http_status,
                  cached: side.cached,
                  is_mock: side.is_mock,
                  response_headers: side.response_headers,
                  response_meta: side.response_meta,
                  stt: side.stt,
                  prism_verdict: battle.prism_verdict,
                },
                null,
                2
              )}
            </pre>
          )}

          {tab === "dsp" && (
            <div className="grid grid-cols-2 gap-2 font-mono text-xs sm:grid-cols-4">
              {Object.entries(side.dsp)
                .filter(([k]) => k !== "waveform_peaks" && k !== "anomaly_markers")
                .map(([k, v]) => (
                  <div key={k} className="rounded border border-arcade-border bg-arcade-bg p-2">
                    <div className="text-[10px] text-slate-400">{k}</div>
                    <div className="mt-0.5 truncate font-semibold text-white">
                      {typeof v === "object" ? JSON.stringify(v) : String(v)}
                    </div>
                  </div>
                ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
