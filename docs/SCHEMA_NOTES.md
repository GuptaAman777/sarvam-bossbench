# Sarvam BossBench — Verified Schema Notes

Extracted directly from the Sarvam preview Fern documentation downloaded into `docs/` (2026-12-24).

- Source index: `docs/llms.txt`
- Primary guides: `docs/bulbul_v4_pro.md`, `docs/tts_rest_api.md`, `docs/tts_http_stream.md`, `docs/tts_voices.md`, `docs/bulbul_model.md`, `docs/stt_rest_api.md`, `docs/sarvam_prism.md`, `docs/build_with_ai.md`

---

## 1. Global Conventions

- **Base URL:** `https://api.sarvam.ai`
- **Auth header (every endpoint):** `api-subscription-key: $SARVAM_API_KEY`
  - `Authorization: Bearer <key>` is also accepted on speech/text/chat/decisions APIs, but BossBench always sends `api-subscription-key`.
- **Common error codes:**
  - `400`: Invalid request / text too long / invalid speaker / invalid language / `opus` at 22050 Hz / streaming disabled for account
  - `402`: Empty credit balance (`insufficient_quota_error`) — do not retry
  - `403`: Missing or invalid API key (`invalid_api_key_error`)
  - `404`: Unknown `model` (Prism)
  - `422`: On TTS `bulbul:v4-pro`, account not enabled for Pro. On Prism, validation error with `error.param`
  - `429` / `502` / `503` / `504`: Rate limit / backend / overloaded / timeout — respect `Retry-After` if present
- **Odia code quirk:** `od-IN` on TTS and STT REST (speaker IDs use `or`).

---

## 2. Text-to-Speech — `bulbul:v4-pro` (Challenger) vs `bulbul:v4-flash` / `bulbul:v3` (Baseline)

### Endpoints
1. **REST:** `POST https://api.sarvam.ai/text-to-speech`
   - Returns JSON:
     ```json
     {
       "request_id": "...",
       "audios": ["<base64 encoded audio>"],
       "warnings": ["..."]
     }
     ```
   - `warnings` (optional, especially on `bulbul:v4-pro`): reports modified/unsupported emotion tags or skipped QA checks. Always log both `warnings` and `request_id`.
2. **HTTP Stream:** `POST https://api.sarvam.ai/text-to-speech/stream`
   - Same JSON body; returns raw audio bytes (`mp3` by default).
   - Warnings arrive in the `x-tts-warnings` HTTP response header as a JSON list.
   - Note: HTTP streaming for `bulbul:v4-pro` is enabled separately per account (returns `400` if disabled).
3. **WebSocket:** `bulbul:v4-pro` is **NOT** available on WebSocket.

### Model IDs & Limits
| Model | Role | Max Chars (REST) | Max Chars (Stream) | Default Speaker | Client Timeout |
| --- | --- | --- | --- | --- | --- |
| `bulbul:v4-pro` | Challenger (limited access) | **500** (tags included) | **500** (tags included) | `shubh_en_narration_gentle` | **90s** (>60s required) |
| `bulbul:v4-flash` | Recommended public baseline | 2,500 | 3,500 | `shubh_enhi_ads` | 30–60s |
| `bulbul:v3` | Legacy API default (when `model` omitted) | 2,500 | 3,500 | `shubh` | 30–60s |

> **Important:** Speaker IDs are case-sensitive (lowercase) and must match the chosen `model`!
> - `bulbul:v4-pro` accepts v4 Flash persona IDs *except* the 39 Odia/Telugu/Kannada/Tamil/Malayalam voices added in December 2026 (sending one returns `400` with valid list).
> - `bulbul:v3` uses 37 short names (`shubh`, `ritu`, `ishita`, `simran`, etc.) and rejects v4 persona IDs.
> - BossBench defaults baseline to `bulbul:v4-flash` (configurable to `bulbul:v3` via `SARVAM_BASELINE_TTS_MODEL`), and always sends an explicit model-compatible `speaker`.

### Request Parameters
| Field | Type | Range / Values | Notes |
| --- | --- | --- | --- |
| `text` | string | Required, 1–500 (`v4-pro`) / 1–2,500 (`v4-flash`, `v3`) | Tags included in char count |
| `language_code` | string | Required: `hi-IN`, `bn-IN`, `ta-IN`, `te-IN`, `gu-IN`, `kn-IN`, `ml-IN`, `mr-IN`, `pa-IN`, `od-IN`, `en-IN` | Native script recommended for Indic words |
| `model` | string | `bulbul:v4-pro`, `bulbul:v4-flash`, `bulbul:v3` | Always set explicitly |
| `speaker` | string | Model-specific persona ID | Always set explicitly |
| `pace` | number | `0.5`–`2.0` (default `1.0`) | Speed multiplier |
| `pitch` | number | `-0.5`–`0.5` (default `0.0`) | Small changes recommended |
| `loudness` | number | `0.1`–`2.5` (default `1.0`) | Volume multiplier |
| `speech_sample_rate` | integer | `8000`, `16000`, `22050` (default), `24000`; REST also accepts `32000`, `44100`, `48000` | BossBench requests `22050` WAV by default for exact PCM DSP |
| `output_audio_codec` | string | `wav` (default), `mp3`, `aac`, `flac`, `linear16`, `mulaw`, `alaw`, `opus` | `opus` fails with `400` at `22050` Hz |
| `dict_id` | string | Optional (`p_xxxxxxxx`) | Pronunciation dictionary |
| `temperature` | number | `0.01`–`1.0` (default `0.6`) | **No effect on `bulbul:v4-pro`** |
| `enable_preprocessing` | boolean | default `false` | **No effect on `bulbul:v4-pro`** |
| `enable_cached_responses` | boolean | optional | **No effect on `bulbul:v4-pro`** |

### `bulbul:v4-pro` Expressive Tags (English only, 12 total)
- **Emotion tags (8, place before sentence, closable e.g. `</sad>`):**
  `<happy>`, `<sad>`, `<angry>`, `<fear>`, `<confused>`, `<lust>`, `<whisper>`, `<shout>`
- **Sound tags (4, place inline at pause, NEVER closed):**
  `[LAUGH]`, `[CRY]`, `[SIGH]`, `[COUGH]`
- Any other tag (`[YAWN]`, `[/LAUGH]`, SSML, HTML, `(whispering)`) is spoken aloud!
- Text with *only* emotion tags and no words returns `400`.
- `happy`, `angry`, `shout` are most reliable; `cry`, `cough`, `lust` vary most; `<whisper>` fades fastest across multiple sentences.

### Selected Verified Pro-Compatible Voices (from `docs/bulbul_v4_pro.md`)
- Companion / General: `aparna_en_companion`, `roopa_hi_companion`, `shubh_enhi_companion`, `shubh_en_narration_gentle`
- Customer care: `ishita_enhi_customer_expressive`, `aarti_hi_customer`, `aparna_hi_customer`, `simran_en_customer`, `neha_en_customer`
- Banking / Recovery: `shubh_enhi_banking`, `simran_enhi_banking_expressive`, `ishita_hi_banking`, `roopa_hi_recovery`
- Horror / Suspense: `mukul_hi_suspense`, `rustom_en_suspense`, `shubh_hi_stories_mixed`
- Soft / Whisper-like: `simran_hi_latenight`, `ratan_hi_latenight_warm`, `chandrika_en_stories`, `neha_en_latenight`
- News / Sports: `ashok_hi_news`, `simran_hi_news_breaking`, `ratan_hi_sports`, `ashwin_en_sports_energetic`
- Podcast / Casual: `ritu_hi_conversation`, `simran_hi_conversation`, `mohit_hi_conversational`, `dev_en_conversational`
- Ads / Reels: `ishita_hi_ads_informal`, `shubh_hi_ads`, `sunny_hi_reels`, `ojas_en_social`
- Regional narration: `mrunal_mr_narration`, `gokul_ta_narration`, `kavitha_te_narration`, `suchitra_kn_narration`, `harpreet_pa_narration`

*(For `bulbul:v3` baseline comparison, short names like `shubh`, `ishita`, `simran`, `ritu`, `neha`, `ratan`, `varun` are verified in `docs/bulbul_model.md`.)*

---

## 3. Speech-to-Text — `saaras:v4`

- **Endpoint:** `POST https://api.sarvam.ai/speech-to-text` (`multipart/form-data`)
- **Auth header:** `api-subscription-key: $SARVAM_API_KEY`
- **Model:** `saaras:v4` (note: `saaras:v3` and `saaras:v2.5` are deprecated/legacy)
- **Max duration:** 30 seconds per sync REST request
- **Form fields:**
  - `file`: audio file upload (WAV 16-bit PCM mono recommended)
  - `model`: `"saaras:v4"`
  - `mode`: `"transcribe"` | `"translate"` | `"verbatim"` | `"translit"` | `"codemix"` (BossBench uses `codemix` for code-mixed Bosses or `verbatim` when checking exact spoken artifacts like leaked tags!)
  - `language_code`: optional BCP-47 (`hi-IN`, `en-IN`, `od-IN`, etc.) — omit for auto-detect
  - `keyterms`: optional JSON string array (up to 50 terms, 64 chars each) — `saaras:v4` only
  - `timestamp_granularity`: optional `"word"` or `"segment"` (do NOT use deprecated `with_timestamps`)
- **Response JSON:**
  ```json
  {
    "request_id": "...",
    "transcript": "...",
    "language_code": "hi-IN",
    "language_probability": 1.0,
    "words": [{ "text": "...", "start": 0.0, "end": 0.4 }]
  }
  ```

---

## 4. Probabilistic Judge — `sarvam-prism`

- **Endpoint:** `POST https://api.sarvam.ai/v2/systemone` (`application/json`)
- **Auth header:** `api-subscription-key: $SARVAM_API_KEY`
- **Model:** `sarvam-prism` (System-1 decision model built on Sarvam 105B, NO streaming, NO text generation)
- **Request JSON:**
  ```json
  {
    "model": "sarvam-prism",
    "state": { "...": "compact JSON object or string" },
    "questions": {
      "winner": {
        "type": "choice",
        "instructions": "...",
        "criteria": {
          "BETA_BETTER": "...",
          "BASELINE_BETTER": "...",
          "TIE": "...",
          "BOTH_FAILED": "..."
        }
      },
      "tag_leak_risk": {
        "type": "noul",
        "instructions": "..."
      },
      "beta_intelligibility": {
        "type": "score",
        "instructions": "...",
        "criteria": ["unusable", "poor", "acceptable", "good", "excellent"]
      }
    }
  }
  ```
- **Strict key rules:** Only `type`, `instructions`, `criteria` allowed inside each question (extra keys return `422`). No `temperature`, `max_tokens`, or `stream`.
- **Limits:** 32,768 tokens per question, 2–255 `choice` options, 2–10 `score` levels, 60s timeout.
- **Response JSON:**
  ```json
  {
    "model": "sarvam-prism",
    "answers": {
      "winner": {
        "type": "choice",
        "choice": "BETA_BETTER",
        "confidence": 0.7065,
        "probabilities": { "BETA_BETTER": 0.80, "BASELINE_BETTER": 0.10, "TIE": 0.08, "BOTH_FAILED": 0.02 }
      },
      "tag_leak_risk": { "type": "noul", "noul": 0.05 },
      "beta_intelligibility": {
        "type": "score",
        "score": 3.4,
        "confidence": 0.68,
        "legend": { "0": "unusable", "...": "..." },
        "probabilities": { "0": 0.01, "...": "..." }
      }
    },
    "usage": { "input_tokens": 220, "output_tokens": 0 }
  }
  ```
- **Pricing note:** ₹4 / 1M input tokens, ₹0 / 1M output tokens. Top probability (`probabilities[choice]`) is the calibrated value; `confidence` is rescaled `(p_top - 1/n) / (1 - 1/n)`.
