export interface HealthResponse {
  status: string;
  dry_run: boolean;
  beta_tts_model: string;
  baseline_tts_model: string;
  stt_model: string;
  prism_model: string;
  enable_prism_judge: boolean;
  live_calls_used: number;
  max_live_api_calls: number;
  cache_hits: number;
  mock_calls: number;
  cached_entries: number;
  bugs_logged: number;
  battles_total: number;
}

export interface BossCase {
  id: string;
  chaos_tier: 1 | 2 | 3;
  label: string;
  language_code: string;
  stt_mode: string;
  beta_speaker: string;
  baseline_speaker: string;
  text: string;
  invariants: string[];
  strip_tags_for_baseline?: boolean;
  notes?: string;
}

export interface BossStats {
  runs: number;
  beta_pass: number;
  beta_warn: number;
  beta_fail: number;
  beta_wins: number;
  pass_rate_pct: number | null;
}

export interface BossDefinition {
  id: string;
  name: string;
  subtitle: string;
  icon: string;
  focus: string;
  cases: BossCase[];
  stats: BossStats;
}

export interface BossesResponse {
  schema_source: string;
  beta_model: string;
  beta_max_chars: number;
  baseline_model: string;
  bosses: BossDefinition[];
}

export interface AnomalyMarker {
  kind: "clipping" | "cutoff" | "dead_air";
  start_ratio: number;
  end_ratio: number;
  detail: string;
}

export interface DspMetrics {
  sample_rate: number;
  duration_sec: number;
  ttfa_ms: number;
  total_latency_ms: number;
  rtf: number;
  chars_per_sec: number;
  spoken_char_count: number;
  peak_dbfs: number;
  rms_dbfs: number;
  clipping_count: number;
  leading_silence_ms: number;
  trailing_silence_ms: number;
  max_internal_dead_air_ms: number;
  final_30ms_rms_dbfs: number;
  abrupt_cutoff_flag: boolean;
  waveform_peaks: number[];
  anomaly_markers: AnomalyMarker[];
  flags: string[];
  decode_error: string | null;
}

export interface WordDiffToken {
  op: "equal" | "insert" | "delete" | "replace";
  ref: string;
  hyp: string;
}

export interface TextEvalMetrics {
  reference_normalized: string;
  transcript_raw: string;
  transcript_normalized: string;
  wer: number;
  cer: number;
  expected_entities: string[];
  matched_entities: string[];
  normalized_matches?: string[];
  missing_entities: string[];
  entity_survival_rate: number;
  script_mismatch: boolean;
  leaked_tags: string[];
  word_diff: WordDiffToken[];
  flags: string[];
}

export interface SideVerdict {
  status: "PASS" | "WARN" | "FAIL";
  severity: "P0" | "P1" | "P2" | "P3" | null;
  score: number;
  anomaly_flags: string[];
}

export interface SideResult {
  side: "baseline" | "beta";
  model: string;
  endpoint: string;
  cache_key: string;
  cached: boolean;
  credits_delta: number;
  is_mock: boolean;
  http_status: number;
  request_json: Record<string, unknown>;
  response_headers: Record<string, string>;
  response_meta: Record<string, unknown>;
  warnings: string[];
  audio_path: string | null;
  audio_url: string | null;
  stt: {
    model: string;
    mode: string;
    cached: boolean;
    http_status: number | null;
    transcript: string;
    latency_ms: number;
    request_id: string | null;
  };
  dsp: DspMetrics;
  text_eval: TextEvalMetrics;
  verdict: SideVerdict;
  repro_curl: string;
}

export interface PrismVerdict {
  model: string;
  answers: {
    winner?: {
      type: "choice";
      choice: "BETA_BETTER" | "BASELINE_BETTER" | "TIE" | "BOTH_FAILED";
      confidence: number;
      probabilities: Record<string, number>;
    };
    needs_human_review?: {
      type: "noul";
      noul: number;
    };
    beta_intelligibility?: {
      type: "score";
      score: number;
      confidence: number;
      legend: Record<string, string>;
      probabilities: Record<string, number>;
    };
    improvisation_quality?: {
      type: "choice";
      choice: "EXACT_MATCH" | "GOOD_IMPROVISATION" | "MINOR_DRIFT" | "HARMFUL_MUTATION";
      confidence: number;
      probabilities: Record<string, number>;
    };
    baseline_improvisation_quality?: {
      type: "choice";
      choice: "EXACT_MATCH" | "GOOD_IMPROVISATION" | "MINOR_DRIFT" | "HARMFUL_MUTATION";
      confidence: number;
      probabilities: Record<string, number>;
    };
  };
  usage?: {
    input_tokens: number;
    output_tokens: number;
  };
}

export interface BattleRunResponse {
  id: string;
  boss_id: string;
  boss_name: string;
  case_id: string;
  chaos_tier: number;
  input_text: string;
  params: Record<string, unknown>;
  baseline: SideResult;
  beta: SideResult;
  deltas: {
    ttfa_ms_delta: number;
    latency_ms_delta: number;
    wer_delta: number;
    cer_delta: number;
    entity_survival_delta: number;
    score_delta: number;
  };
  prism_verdict: PrismVerdict | null;
  prism_cached: boolean;
  prism_curl: string | null;
  winner: "beta" | "baseline" | "tie" | "both_fail";
  blind_human_vote: "beta" | "baseline" | "tie" | "both_fail" | null;
  user_comment?: string;
  dry_run: boolean;
  created_at: string;
}

export interface DriftHop {
  hop: number;
  input_text: string;
  transcript: string;
  audio_url: string | null;
  audio_path: string | null;
  duration_sec: number;
  waveform_peaks?: number[];
  anomaly_markers?: AnomalyMarker[];
  cer: number;
  wer: number;
  entity_survival_rate: number;
  missing_entities: string[];
  dsp_flags: string[];
  cached: boolean;
}

export interface DriftChain {
  id: string;
  model: string;
  hops: DriftHop[];
  created_at: string;
}

export interface DriftRunResponse {
  id?: string;
  case_id: string;
  start_text: string;
  invariants: string[];
  beta: DriftChain;
  baseline: DriftChain | null;
  human_vote?: "beta" | "baseline" | "tie" | "both_fail" | null;
  user_comment?: string;
  dry_run: boolean;
  created_at?: string;
}

export interface BurstResultItem {
  index: number;
  status_code: number;
  ttfa_ms: number;
  total_latency_ms: number;
  cached: boolean;
  abrupt_cutoff: boolean;
  clipping_count: number;
  error: unknown;
  request_id: string | null;
}

export interface BurstRunResponse {
  id: string;
  model: string;
  model_target: "beta" | "baseline";
  concurrency: number;
  p50_ms: number;
  p95_ms: number;
  error_rate: number;
  cutoff_count: number;
  status_histogram: Record<string, number>;
  results: BurstResultItem[];
  user_comment?: string;
  dry_run: boolean;
  created_at: string;
}

export interface BugTicket {
  id: string;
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
  created_at: string;
}

export interface ExportFeedbackResponse {
  feedback_path: string;
  filename?: string;
  report_writer?: string;
  triage_bundle_path: string;
  markdown: string;
  bundle: Record<string, unknown>;
}

export type ActiveView =
  | "boss_1_codemix"
  | "boss_2_numbers"
  | "boss_3_expressive"
  | "boss_4_drift"
  | "boss_5_boundary"
  | "lang_sweep"
  | "sandbox"
  | "bugs";

export interface LangSweepResult {
  language_code: string;
  label: string;
  input_text: string;
  beta: SideResult;
  baseline: SideResult;
  winner: "beta" | "baseline" | "tie" | "both_fail";
  user_comment: string;
  created_at: string;
  audio_available: boolean;
}

export interface LangSweepPreset {
  id: string;
  label: string;
  description: string;
}

export interface LangSweepItem {
  language_code: string;
  name: string;
  native_name: string;
  beta_speaker: string;
  baseline_speaker: string;
  text: string;
  invariants: string[];
  active_text?: string;
  active_invariants?: string[];
  active_preset?: string;
  result: LangSweepResult | null;
}

export interface LangSweepResponse {
  beta_model: string;
  baseline_model: string;
  stt_model: string;
  default_stt_mode?: "verbatim" | "transcribe" | "codemix";
  dry_run: boolean;
  active_preset?: string;
  presets?: LangSweepPreset[];
  languages: LangSweepItem[];
  completed?: string[];
  errors?: Array<{ language_code: string; error: string }>;
  model?: string;
  theme?: string;
  latency_ms?: number;
  generated_count?: number;
}
