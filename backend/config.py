from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    sarvam_api_key: str = ""
    sarvam_base_url: str = "https://api.sarvam.ai"

    # Verified model IDs from docs/SCHEMA_NOTES.md
    sarvam_beta_tts_model: str = "bulbul:v4-pro"
    sarvam_baseline_tts_model: str = "bulbul:v4-flash"
    sarvam_beta_default_speaker: str = "aparna_en_companion"
    sarvam_baseline_default_speaker: str = "shubh_enhi_ads"
    sarvam_stt_model: str = "saaras:v4"
    sarvam_prism_model: str = "sarvam-prism"
    sarvam_llm_model: str = "sarvam-105b-conversations"

    # Guardrails
    dry_run: bool = True
    max_live_api_calls: int = 250
    default_timeout_sec: float = 90.0
    enable_prism_judge: bool = True

    # Storage paths
    database_path: str = "data/bossbench.db"
    audio_dir: str = "data/audio"

    @property
    def db_path(self) -> Path:
        p = Path(self.database_path)
        return p if p.is_absolute() else REPO_ROOT / p

    @property
    def audio_path(self) -> Path:
        p = Path(self.audio_dir)
        return p if p.is_absolute() else REPO_ROOT / p

    @property
    def fixtures_path(self) -> Path:
        return REPO_ROOT / "backend" / "fixtures" / "bosses.json"

    @property
    def feedback_output_path(self) -> Path:
        return REPO_ROOT / "FEEDBACK.md"

    @property
    def triage_bundle_path(self) -> Path:
        return REPO_ROOT / "data" / "triage_bundle.json"

    def default_speaker_for_model(self, model: str) -> str:
        if model == "bulbul:v4-pro":
            return self.sarvam_beta_default_speaker or "shubh_en_narration_gentle"
        if model == "bulbul:v4-flash":
            return self.sarvam_baseline_default_speaker or "shubh_enhi_ads"
        if model == "bulbul:v3":
            return "shubh"
        return self.sarvam_beta_default_speaker

    def max_chars_for_model(self, model: str, streaming: bool = False) -> int:
        if model == "bulbul:v4-pro":
            return 500
        return 3500 if streaming else 2500


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
