from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class TTSParams(BaseModel):
    speaker: str | None = None
    language_code: str = "hi-IN"
    pace: float | None = Field(default=None, ge=0.5, le=2.0)
    pitch: float | None = Field(default=None, ge=-0.5, le=0.5)
    loudness: float | None = Field(default=None, ge=0.1, le=2.5)
    speech_sample_rate: int | None = 22050
    output_audio_codec: str | None = "wav"
    dict_id: str | None = None
    temperature: float | None = Field(default=None, ge=0.01, le=1.0)
    enable_preprocessing: bool | None = None
    use_stream: bool = False


class BattleRunRequest(BaseModel):
    boss_id: str = "boss_1_codemix"
    case_id: str = "b1_t1"
    chaos_tier: int = Field(default=1, ge=1, le=3)
    custom_text: str | None = None
    invariants: list[str] | None = None
    stt_mode: str = "codemix"
    language_code: str | None = None
    beta_params: dict[str, Any] | None = None
    baseline_params: dict[str, Any] | None = None
    force_refresh: bool = False


class VoteRequest(BaseModel):
    vote: Literal["beta", "baseline", "tie", "both_fail"]


class CommentRequest(BaseModel):
    comment: str = Field(default="", max_length=4000)


class DriftFeedbackRequest(BaseModel):
    human_vote: Literal["beta", "baseline", "tie", "both_fail"] | None = None
    user_comment: str | None = Field(default=None, max_length=4000)


class GeneratePromptRequest(BaseModel):
    chaos_type: Literal["code_mix", "numbers_codes", "expressive_tags", "code_tech", "adversarial_weird", "random"] = "random"
    language_code: str = "hi-IN"
    chaos_tier: int | None = Field(default=None, ge=1, le=3)
    boss_name: str | None = Field(default=None, max_length=120)
    custom_hint: str = Field(default="", max_length=300)
    model: Literal[
        "sarvam-105b-conversations",
        "sarvam-105b",
        "deepseekv4.1-flash-1214",
        "deepseekv4.1-flash-1017-interactive",
        "deepseekv4-pro",
    ] | None = None
    temperature: float = Field(default=0.95, ge=0.0, le=2.0)
    max_chars: int = Field(default=420, ge=40, le=490)


class ExportFeedbackRequest(BaseModel):
    ai_model: Literal[
        "sarvam-105b-conversations",
        "sarvam-105b",
        "deepseekv4.1-flash-1214",
        "deepseekv4.1-flash-1017-interactive",
        "deepseekv4-pro",
        "none",
    ] = "sarvam-105b-conversations"
    output_filename: Literal["FEEDBACK.md", "FEEDBACK_EXPORT.md"] = "FEEDBACK_EXPORT.md"


class SettingsUpdateRequest(BaseModel):
    max_live_api_calls: int | None = Field(default=None, ge=1, le=100000)
    dry_run: bool | None = None
    sarvam_api_key: str | None = Field(default=None, max_length=256)
    sarvam_llm_model: Literal[
        "sarvam-105b-conversations",
        "sarvam-105b",
        "deepseekv4.1-flash-1214",
        "deepseekv4.1-flash-1017-interactive",
        "deepseekv4-pro",
    ] | None = None


class CacheResetRequest(BaseModel):
    scope: Literal["voices", "all"] = "voices"


class LangSweepRunRequest(BaseModel):
    language_codes: list[str] | None = None
    custom_texts: dict[str, str] | None = None
    stt_mode: Literal["verbatim", "transcribe", "codemix"] = "verbatim"
    force_refresh: bool = False


class LangSweepPresetRequest(BaseModel):
    preset_id: str = "order_default"


class LangSweepGenerateRequest(BaseModel):
    custom_hint: str = ""
    model: str | None = None


class DriftRunRequest(BaseModel):
    case_id: str = "b4_t1"
    text: str | None = None
    language_code: str = "hi-IN"
    invariants: list[str] | None = None
    hops: int = Field(default=4, ge=1, le=6)
    compare_baseline: bool = True
    beta_speaker: str | None = None
    baseline_speaker: str | None = None
    force_refresh: bool = False


class BurstRunRequest(BaseModel):
    model_target: Literal["beta", "baseline"] = "beta"
    concurrency: int = Field(default=5, ge=1, le=10)
    text: str = "<happy>Namaste! Aapka order confirm ho gaya hai."
    language_code: str = "hi-IN"
    speaker: str | None = None
    use_stream: bool = False
    force_refresh: bool = False


class BugCreateRequest(BaseModel):
    battle_run_id: str | None = None
    severity: Literal["P0", "P1", "P2", "P3"] = "P2"
    category: str = "Pronunciation / Text Eval"
    title: str = Field(min_length=3, max_length=200)
    summary: str = ""
    repro_curl: str = ""
    expected_behavior: str = ""
    actual_behavior: str = ""
    audio_path: str | None = None
    dsp_snapshot: dict[str, Any] | None = None


class HealthResponse(BaseModel):
    status: str = "ok"
    dry_run: bool
    beta_tts_model: str
    baseline_tts_model: str
    stt_model: str
    prism_model: str
    enable_prism_judge: bool
    live_calls_used: int
    max_live_api_calls: int
    cache_hits: int
    mock_calls: int
    cached_entries: int
    bugs_logged: int
    battles_total: int
