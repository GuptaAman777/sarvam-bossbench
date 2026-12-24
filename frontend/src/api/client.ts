import type {
  BattleRunResponse,
  BossesResponse,
  BugTicket,
  BurstRunResponse,
  DriftRunResponse,
  ExportFeedbackResponse,
  HealthResponse,
  LangSweepResponse,
} from "../types";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      detail = data.detail || JSON.stringify(data);
    } catch {
      // keep status text
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () => req<HealthResponse>("/api/health"),
  getBosses: () => req<BossesResponse>("/api/bosses"),
  runBattle: (body: {
    boss_id: string;
    case_id: string;
    chaos_tier: number;
    custom_text?: string;
    invariants?: string[];
    stt_mode?: string;
    language_code?: string;
    beta_params?: Record<string, unknown>;
    baseline_params?: Record<string, unknown>;
    force_refresh?: boolean;
  }) => req<BattleRunResponse>("/api/battle/run", { method: "POST", body: JSON.stringify(body) }),
  getLatestBattle: (bossId: string, caseId: string) =>
    req<{ run: BattleRunResponse | null }>(
      `/api/battle/latest?boss_id=${encodeURIComponent(bossId)}&case_id=${encodeURIComponent(caseId)}`
    ),
  voteBattle: (runId: string, vote: "beta" | "baseline" | "tie" | "both_fail") =>
    req<{ id: string; blind_human_vote: string }>(`/api/battle/${runId}/vote`, {
      method: "POST",
      body: JSON.stringify({ vote }),
    }),
  saveBattleComment: (runId: string, comment: string) =>
    req<{ id: string; user_comment: string }>(`/api/battle/${runId}/comment`, {
      method: "POST",
      body: JSON.stringify({ comment }),
    }),
  clearBattleAudio: (runId: string) =>
    req<{
      run_id: string;
      deleted_cache_rows: number;
      deleted_audio_files: number;
      message: string;
    }>(`/api/battle/${runId}/clear-audio`, { method: "POST" }),
  runDrift: (body: {
    case_id: string;
    text?: string;
    language_code?: string;
    invariants?: string[];
    hops?: number;
    compare_baseline?: boolean;
    beta_speaker?: string;
    force_refresh?: boolean;
  }) => req<DriftRunResponse>("/api/drift/run", { method: "POST", body: JSON.stringify(body) }),
  getLatestDrift: (caseId?: string) =>
    req<{ session: DriftRunResponse | null }>(
      caseId ? `/api/drift/latest?case_id=${encodeURIComponent(caseId)}` : "/api/drift/latest"
    ),
  saveDriftFeedback: (
    sessionId: string,
    body: { human_vote?: "beta" | "baseline" | "tie" | "both_fail"; user_comment?: string }
  ) =>
    req<{ id: string; human_vote: string | null; user_comment: string }>(
      `/api/drift/${sessionId}/feedback`,
      { method: "POST", body: JSON.stringify(body) }
    ),
  runBurst: (body: {
    model_target: "beta" | "baseline";
    concurrency: number;
    text: string;
    language_code?: string;
    speaker?: string;
    use_stream?: boolean;
    force_refresh?: boolean;
  }) => req<BurstRunResponse>("/api/burst/run", { method: "POST", body: JSON.stringify(body) }),
  getLatestBurst: () => req<{ burst: BurstRunResponse | null }>("/api/burst/latest"),
  saveBurstComment: (runId: string, comment: string) =>
    req<{ id: string; user_comment: string }>(`/api/burst/${runId}/comment`, {
      method: "POST",
      body: JSON.stringify({ comment }),
    }),
  getBugs: (severity?: string) =>
    req<{ bugs: BugTicket[] }>(severity ? `/api/bugs?severity=${encodeURIComponent(severity)}` : "/api/bugs"),
  createBug: (body: {
    battle_run_id?: string | null;
    severity: "P0" | "P1" | "P2" | "P3";
    category: string;
    title: string;
    summary: string;
    repro_curl: string;
    expected_behavior: string;
    actual_behavior: string;
    audio_path?: string | null;
    dsp_snapshot?: Record<string, unknown> | null;
  }) => req<BugTicket>("/api/bugs", { method: "POST", body: JSON.stringify(body) }),
  deleteBug: (id: string) => req<{ deleted: boolean; id: string }>(`/api/bugs/${id}`, { method: "DELETE" }),
  triageNotesToBugs: () =>
    req<{
      created_count: number;
      created_bugs: BugTicket[];
      scanned_notes: number;
      model: string;
      latency_ms: number;
      message: string;
    }>("/api/bugs/triage-notes", { method: "POST" }),
  exportFeedback: (body?: {
    ai_model:
      | "sarvam-105b"
      | "sarvam-105b-conversations"
      | "deepseekv4.1-flash-1214"
      | "deepseekv4.1-flash-1017-interactive"
      | "deepseekv4-pro"
      | "none";
    output_filename: "FEEDBACK.md" | "FEEDBACK_EXPORT.md";
  }) =>
    req<ExportFeedbackResponse>("/api/export/feedback", {
      method: "POST",
      body: JSON.stringify(body ?? { ai_model: "none", output_filename: "FEEDBACK_EXPORT.md" }),
    }),
  getSettings: () =>
    req<{
      dry_run: boolean;
      max_live_api_calls: number;
      sarvam_llm_model: string;
      live_calls_used: number;
      cache_hits: number;
      cached_entries: number;
      cached_tts_entries: number;
      cached_audio_files: number;
      storage?: {
        audio_bytes: number;
        db_bytes: number;
        other_bytes: number;
        total_bytes: number;
      };
      has_api_key: boolean;
      api_key_masked: string;
      env_storage_note: string;
    }>("/api/settings"),
  updateSettings: (body: {
    max_live_api_calls?: number;
    dry_run?: boolean;
    sarvam_llm_model?: string;
    sarvam_api_key?: string;
  }) =>
    req<{
      dry_run: boolean;
      max_live_api_calls: number;
      sarvam_llm_model: string;
      live_calls_used: number;
      cache_hits: number;
      cached_entries: number;
      cached_tts_entries: number;
      cached_audio_files: number;
      storage?: {
        audio_bytes: number;
        db_bytes: number;
        other_bytes: number;
        total_bytes: number;
      };
      has_api_key: boolean;
      api_key_masked: string;
      env_storage_note: string;
    }>("/api/settings", { method: "POST", body: JSON.stringify(body) }),
  resetCache: (scope: "voices" | "all") =>
    req<{
      scope: string;
      deleted_cache_rows: number;
      deleted_audio_files: number;
      message: string;
    }>("/api/cache/reset", { method: "POST", body: JSON.stringify({ scope }) }),
  getLangSweep: () => req<LangSweepResponse>("/api/lang-sweep"),
  runLangSweep: (body?: {
    language_codes?: string[];
    custom_texts?: Record<string, string>;
    stt_mode?: "verbatim" | "transcribe" | "codemix";
    force_refresh?: boolean;
  }) =>
    req<LangSweepResponse>("/api/lang-sweep/run", {
      method: "POST",
      body: JSON.stringify(body ?? {}),
    }),
  applyLangSweepPreset: (presetId: string) =>
    req<LangSweepResponse>("/api/lang-sweep/preset", {
      method: "POST",
      body: JSON.stringify({ preset_id: presetId }),
    }),
  generateLangSweepPrompts: (body?: { custom_hint?: string; model?: string }) =>
    req<LangSweepResponse>("/api/lang-sweep/generate-prompts", {
      method: "POST",
      body: JSON.stringify(body ?? {}),
    }),
  saveLangSweepComment: (languageCode: string, comment: string) =>
    req<{ language_code: string; user_comment: string }>(
      `/api/lang-sweep/${encodeURIComponent(languageCode)}/comment`,
      { method: "POST", body: JSON.stringify({ comment }) }
    ),
  clearLangSweepAudio: (languageCode: string) =>
    req<LangSweepResponse & { deleted_cache_rows: number; deleted_audio_files: number; message: string }>(
      `/api/lang-sweep/${encodeURIComponent(languageCode)}/clear-audio`,
      { method: "POST" }
    ),
  aiDraftLangSweepBug: (languageCode: string, model?: string) =>
    req<{
      language_code: string;
      model: string;
      latency_ms: number;
      dry_run: boolean;
      bug_draft: {
        battle_run_id: string | null;
        severity: "P0" | "P1" | "P2" | "P3";
        category: string;
        title: string;
        summary: string;
        repro_curl: string;
        expected_behavior: string;
        actual_behavior: string;
        audio_path: string | null;
        dsp_snapshot: Record<string, unknown> | null;
      };
    }>(`/api/lang-sweep/${encodeURIComponent(languageCode)}/ai-draft-bug`, {
      method: "POST",
      body: JSON.stringify(model ? { model } : {}),
    }),
  generatePrompt: (body: {
    chaos_type: "code_mix" | "numbers_codes" | "expressive_tags" | "code_tech" | "adversarial_weird" | "random";
    language_code: string;
    chaos_tier?: 1 | 2 | 3;
    boss_name?: string;
    custom_hint?: string;
    model?: string;
    temperature?: number;
    max_chars?: number;
  }) =>
    req<{
      text: string;
      model: string;
      chaos_type: string;
      effective_preset: string;
      language_code: string;
      char_count: number;
      latency_ms: number;
      request_id: string | null;
      dry_run: boolean;
    }>("/api/generate/prompt", { method: "POST", body: JSON.stringify(body) }),
};

export const CHAOS_TYPES = [
  { id: "random", label: "Wild Random Chaos" },
  { id: "code_mix", label: "Mixed Scripts + Slang" },
  { id: "code_tech", label: "Spoken Code & DevOps" },
  { id: "numbers_codes", label: "Numbers / OTP / IFSC" },
  { id: "expressive_tags", label: "Pro Emotion & Sound Tags" },
  { id: "adversarial_weird", label: "Punctuation / Emoji / URL" },
] as const;

export const PRO_EMOTION_TAGS = [
  "<happy>",
  "<sad>",
  "<angry>",
  "<fear>",
  "<confused>",
  "<lust>",
  "<whisper>",
  "<shout>",
];

export const PRO_SOUND_TAGS = ["[LAUGH]", "[CRY]", "[SIGH]", "[COUGH]"];

export const PRO_SPEAKERS = [
  "aparna_en_companion",
  "shubh_enhi_companion",
  "shubh_en_narration_gentle",
  "ishita_enhi_customer_expressive",
  "aarti_hi_customer",
  "simran_en_customer",
  "neha_en_customer",
  "shubh_enhi_banking",
  "simran_enhi_banking_expressive",
  "mukul_hi_suspense",
  "chandrika_en_stories",
  "simran_hi_latenight",
  "ratan_hi_latenight_warm",
  "ashok_hi_news",
  "simran_hi_news_breaking",
  "ritu_hi_conversation",
  "simran_hi_narration",
  "ojas_en_social",
  "ishita_hi_ads_informal",
  "aparna_hi_customer",
];

export const LANGUAGES = [
  { code: "hi-IN", label: "Hindi (hi-IN)" },
  { code: "en-IN", label: "English India (en-IN)" },
  { code: "bn-IN", label: "Bengali (bn-IN)" },
  { code: "ta-IN", label: "Tamil (ta-IN)" },
  { code: "te-IN", label: "Telugu (te-IN)" },
  { code: "gu-IN", label: "Gujarati (gu-IN)" },
  { code: "kn-IN", label: "Kannada (kn-IN)" },
  { code: "ml-IN", label: "Malayalam (ml-IN)" },
  { code: "mr-IN", label: "Marathi (mr-IN)" },
  { code: "pa-IN", label: "Punjabi (pa-IN)" },
  { code: "od-IN", label: "Odia (od-IN)" },
];
