import { useEffect, useState } from "react";
import { Eye, EyeOff, KeyRound, RefreshCw, Save, Settings, ShieldCheck, Trash2, X } from "lucide-react";
import { api } from "../api/client";

interface Props {
  onClose: () => void;
  onChanged: (msg: string, clearedCacheScope?: "voices" | "all") => Promise<void>;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

export function SettingsModal({ onClose, onChanged }: Props) {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [resetting, setResetting] = useState<"voices" | "all" | null>(null);
  const [confirmScope, setConfirmScope] = useState<"voices" | "all" | null>(null);
  const [showKey, setShowKey] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [maxCalls, setMaxCalls] = useState(250);
  const [liveUsed, setLiveUsed] = useState(0);
  const [dryRun, setDryRun] = useState(true);
  const [primaryLlm, setPrimaryLlm] = useState("sarvam-105b-conversations");
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [hasKey, setHasKey] = useState(false);
  const [maskedKey, setMaskedKey] = useState("");
  const [cachedTts, setCachedTts] = useState(0);
  const [cachedAudioFiles, setCachedAudioFiles] = useState(0);
  const [cachedAll, setCachedAll] = useState(0);
  const [storage, setStorage] = useState<{ audio_bytes: number; db_bytes: number; other_bytes: number; total_bytes: number } | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const s = await api.getSettings();
      setMaxCalls(s.max_live_api_calls);
      setLiveUsed(s.live_calls_used);
      setDryRun(s.dry_run);
      setPrimaryLlm(s.sarvam_llm_model || "sarvam-105b-conversations");
      setHasKey(s.has_api_key);
      setMaskedKey(s.api_key_masked);
      setCachedTts(s.cached_tts_entries);
      setCachedAudioFiles(s.cached_audio_files);
      setCachedAll(s.cached_entries);
      setStorage(s.storage ?? null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load settings");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSave = async () => {
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const body: { max_live_api_calls: number; dry_run: boolean; sarvam_llm_model: string; sarvam_api_key?: string } = {
        max_live_api_calls: maxCalls,
        dry_run: dryRun,
        sarvam_llm_model: primaryLlm,
      };
      if (apiKeyInput.trim()) body.sarvam_api_key = apiKeyInput.trim();
      const s = await api.updateSettings(body);
      setMaxCalls(s.max_live_api_calls);
      setDryRun(s.dry_run);
      setHasKey(s.has_api_key);
      setMaskedKey(s.api_key_masked);
      setApiKeyInput("");
      const msg = body.sarvam_api_key
        ? "Settings & local API key saved to .env (live immediately)."
        : `Settings saved (MAX_LIVE_API_CALLS=${s.max_live_api_calls}, mode=${s.dry_run ? "DRY-RUN" : "LIVE"}).`;
      setNotice(msg);
      await onChanged(msg);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to save settings");
    } finally {
      setSaving(false);
    }
  };

  const handleResetCache = async (scope: "voices" | "all") => {
    setResetting(scope);
    setError(null);
    setNotice(null);
    try {
      const res = await api.resetCache(scope);
      setConfirmScope(null);
      await load();
      setNotice(res.message);
      await onChanged(res.message, scope);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to reset cache");
    } finally {
      setResetting(null);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="modal-enter flex max-h-[90vh] w-full max-w-xl flex-col gap-4 overflow-auto rounded-lg border border-arcade-cyan/60 bg-arcade-card p-5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Settings className="h-4 w-4 text-arcade-cyan" />
            <h3 className="font-pixel text-xs text-white">SETTINGS &amp; CACHE</h3>
          </div>
          <button type="button" onClick={onClose} className="text-slate-400 hover:text-white">
            <X className="h-5 w-5" />
          </button>
        </div>

        {error && (
          <div className="rounded border border-red-500/60 bg-red-950/50 px-3 py-2 font-mono text-xs text-red-200">
            {error}
          </div>
        )}
        {notice && (
          <div className="rounded border border-emerald-500/50 bg-emerald-950/40 px-3 py-2 font-mono text-xs text-emerald-200">
            {notice}
          </div>
        )}

        {loading ? (
          <div className="py-6 text-center font-mono text-xs text-slate-400">Loading settings...</div>
        ) : (
          <>
            {/* Section 1: Live Call Limit & Mode */}
            <div className="flex flex-col gap-2.5 rounded-md border border-arcade-border bg-arcade-deep p-3.5 font-mono text-xs">
              <div className="flex items-center justify-between">
                <span className="font-bold text-white">LIVE API CALL LIMIT</span>
                <span className="text-[11px] text-slate-400">Used: {liveUsed} / {maxCalls}</span>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <input
                  type="number"
                  min={1}
                  max={100000}
                  value={maxCalls}
                  onChange={(e) => setMaxCalls(Math.max(1, Number(e.target.value) || 1))}
                  className="w-28 rounded border border-arcade-border bg-arcade-card px-2.5 py-1.5 text-white"
                />
                {[250, 500, 1000, 2500, 5000].map((preset) => (
                  <button
                    key={preset}
                    type="button"
                    onClick={() => setMaxCalls(preset)}
                    className={`rounded border px-2 py-1 text-[10px] font-semibold transition ${
                      maxCalls === preset
                        ? "border-arcade-orange bg-arcade-orange text-slate-950"
                        : "border-arcade-border bg-arcade-card text-slate-300 hover:border-slate-500"
                    }`}
                  >
                    {preset}
                  </button>
                ))}
              </div>

              <label className="mt-1 flex items-center gap-2 text-[11px] text-slate-300">
                <input
                  type="checkbox"
                  checked={dryRun}
                  onChange={(e) => setDryRun(e.target.checked)}
                />
                <span>
                  Enable <strong>DRY-RUN Mock Mode</strong> (0 live credits used when checked)
                </span>
              </label>
            </div>

            {/* Section 1b: Primary AI Prompt Generator */}
            <div className="flex flex-col gap-2 rounded-md border border-arcade-border bg-arcade-deep p-3.5 font-mono text-xs">
              <div className="flex items-center justify-between">
                <span className="font-bold text-white">PRIMARY AI PROMPT GENERATOR</span>
                <span className="text-[10px] text-arcade-cyan">Used by Arena AI button</span>
              </div>
              <select
                value={primaryLlm}
                onChange={(e) => setPrimaryLlm(e.target.value)}
                className="rounded border border-arcade-border bg-arcade-card px-2.5 py-1.5 text-white"
              >
                <option value="sarvam-105b-conversations">sarvam-105b-conversations (fast · Indic slang)</option>
                <option value="deepseekv4.1-flash-1214">DeepSeek V4.1 Flash 1214 (GA · crisp)</option>
                <option value="deepseekv4.1-flash-1017-interactive">DeepSeek V4.1 Flash Interactive (200+ tok/s)</option>
                <option value="deepseekv4-pro">DeepSeek V4 Pro (beta · if provisioned)</option>
                <option value="sarvam-105b">sarvam-105b (reasoning · slower)</option>
              </select>
            </div>

            {/* Section 2: Local API Key */}
            <div className="flex flex-col gap-2 rounded-md border border-arcade-border bg-arcade-deep p-3.5 font-mono text-xs">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 font-bold text-white">
                  <KeyRound className="h-3.5 w-3.5 text-arcade-orange" />
                  SARVAM API KEY
                </span>
                <span className={`text-[10px] font-semibold ${hasKey ? "text-emerald-300" : "text-amber-300"}`}>
                  {hasKey ? `Configured (${maskedKey})` : "Not set"}
                </span>
              </div>

              <div className="relative flex items-center">
                <input
                  type={showKey ? "text" : "password"}
                  value={apiKeyInput}
                  onChange={(e) => setApiKeyInput(e.target.value)}
                  placeholder={hasKey ? "Paste a new key to replace current one..." : "Paste your SARVAM_API_KEY..."}
                  className="w-full rounded border border-arcade-border bg-arcade-card py-1.5 pl-2.5 pr-9 text-white placeholder:text-slate-500"
                  autoComplete="off"
                />
                <button
                  type="button"
                  onClick={() => setShowKey((s) => !s)}
                  className="absolute right-2 text-slate-400 hover:text-white"
                  title={showKey ? "Hide key" : "Show key"}
                >
                  {showKey ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>

              <div className="inline-flex items-start gap-1.5 rounded border border-emerald-500/30 bg-emerald-950/25 px-2.5 py-1.5 text-[10px] text-emerald-200">
                <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span>
                  <strong>Stored locally only</strong> in <code>.env</code> (<code>chmod 600</code>, gitignored). Never sent to browser storage, logs, bug tickets, or exported reports.
                </span>
              </div>
            </div>

            <div className="flex justify-end">
              <button
                type="button"
                onClick={handleSave}
                disabled={saving}
                className="inline-flex items-center gap-1.5 rounded bg-arcade-orange px-4 py-2 font-mono text-xs font-bold text-slate-950 hover:bg-orange-400 disabled:opacity-50 arcade-glow-orange"
              >
                <Save className="h-3.5 w-3.5" />
                {saving ? "SAVING..." : "SAVE SETTINGS"}
              </button>
            </div>

            {/* Section 3: Reset Voice / API Cache */}
            <div className="flex flex-col gap-2.5 rounded-md border border-red-500/30 bg-arcade-deep p-3.5 font-mono text-xs">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 font-bold text-red-200">
                  <RefreshCw className="h-3.5 w-3.5" />
                  RESET CACHE (REGENERATE VOICES)
                </span>
                <span className="text-[10px] text-slate-400">
                  {cachedTts} voice clips · {cachedAudioFiles} files · {cachedAll} total entries
                </span>
              </div>

              {storage && (
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                  <div className="rounded border border-arcade-border bg-arcade-card px-2.5 py-1.5">
                    <div className="text-[9px] text-slate-400">AUDIO (.WAV)</div>
                    <div className="text-xs font-bold text-arcade-orange">{formatBytes(storage.audio_bytes)}</div>
                  </div>
                  <div className="rounded border border-arcade-border bg-arcade-card px-2.5 py-1.5">
                    <div className="text-[9px] text-slate-400">SQLITE DB</div>
                    <div className="text-xs font-bold text-arcade-cyan">{formatBytes(storage.db_bytes)}</div>
                  </div>
                  <div className="rounded border border-arcade-border bg-arcade-card px-2.5 py-1.5">
                    <div className="text-[9px] text-slate-400">EXPORTS / JSON</div>
                    <div className="text-xs font-bold text-slate-200">{formatBytes(storage.other_bytes)}</div>
                  </div>
                  <div className="rounded border border-emerald-500/40 bg-emerald-950/20 px-2.5 py-1.5">
                    <div className="text-[9px] text-emerald-300">TOTAL DATA</div>
                    <div className="text-xs font-bold text-emerald-200">{formatBytes(storage.total_bytes)}</div>
                  </div>
                </div>
              )}

              <p className="text-[11px] text-slate-400">
                Deletes cached audio so pressing <strong>RUN BATTLE</strong> regenerates fresh voices from Sarvam. Your <strong>votes, listening notes, and bug tickets are preserved</strong>.
              </p>

              {confirmScope ? (
                <div className="flex flex-wrap items-center justify-between gap-2 rounded border border-red-500/60 bg-red-950/40 px-3 py-2 text-[11px] text-red-200">
                  <span>
                    Confirm clearing <strong>{confirmScope === "voices" ? "all cached voice clips" : "ALL cached API entries"}</strong>?
                  </span>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => setConfirmScope(null)}
                      className="rounded border border-slate-500 px-2.5 py-1 text-slate-200 hover:bg-slate-800"
                    >
                      Cancel
                    </button>
                    <button
                      type="button"
                      disabled={resetting !== null}
                      onClick={() => handleResetCache(confirmScope)}
                      className="rounded bg-red-500 px-2.5 py-1 font-bold text-white hover:bg-red-400 disabled:opacity-50"
                    >
                      {resetting ? "CLEARING..." : "YES, CLEAR"}
                    </button>
                  </div>
                </div>
              ) : (
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => setConfirmScope("voices")}
                    className="inline-flex items-center gap-1.5 rounded border border-amber-400/60 bg-amber-500/15 px-3 py-1.5 text-[11px] font-bold text-amber-200 hover:bg-amber-500/25"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    RESET VOICE CACHE
                  </button>
                  <button
                    type="button"
                    onClick={() => setConfirmScope("all")}
                    className="inline-flex items-center gap-1.5 rounded border border-red-500/60 bg-red-500/15 px-3 py-1.5 text-[11px] font-bold text-red-200 hover:bg-red-500/25"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    RESET ALL CACHE (TTS + STT + PRISM)
                  </button>
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
