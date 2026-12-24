# Sarvam BossBench — Final Engineering Evaluation & Feedback Report

**Model Under Test:** `bulbul:v4-pro` (Beta) vs. `bulbul:v4-flash` (Public Baseline)  
**Supporting Pipeline:** `saaras:v4` (Round-Trip STT) · `sarvam-prism` (`POST /v2/systemone` Calibrated Judge) · `sarvam-105b-conversations` (`POST /v2/chat/completions` Adversarial Prompt Generator)  
**Date:** 25 December 2026  
**Live Campaign Scope:** **57 live A/B battles**, **5 multi-hop drift sessions** (4 hops each), **2 concurrency burst runs**, **1 HTTP streaming probe**, **75 unique live audio clips**, **207 live API calls** (`260` cache hits saved).  
*(One early `DRY_RUN` smoke battle is excluded from all metrics below so every figure reflects live Sarvam API responses.)*

---

## Executive Summary

**`bulbul:v4-pro` delivers a decisive step-change in expressiveness, naturalness, and emotional fidelity over `bulbul:v4-flash`**, winning **23 of 30 live human listening votes (`76.7%`)**, **3 of 3 Boss 4 multi-hop drift evaluations (`100%`)**, and **31 of 57 calibrated `sarvam-prism` judgments (`54.4%` vs. `19.3%` baseline)**. In particular, Boss 3 (emotion and sound tags), Boss 4 (multi-hop consistency), and long-form narration (`b5_t3`) strongly favored `bulbul:v4-pro`, where listeners repeatedly noted warmer prosody and noticeably less robotic timbre compared to `bulbul:v4-flash`.

The remaining production gaps are targeted and actionable:
1. **Isolated word hallucinations and acronym transpositions** (`b5_t2` `"WAIT..."` → `"Kamat Marts"`, `b2_t3` `"IFSC SBIN"` → `"I F C S P I N"`, `b1_t2` rigid `BIOS` / `FPS` and `"Gen चार"` code-mix bleed).
2. **Tail latency variance on REST** (`p95 = 9.4 s`, outliers up to `11.3 s`), though **HTTP streaming (`POST /text-to-speech/stream`) cut TTFA 4.9× to `305.3 ms`**.
3. **Zero-headroom peak normalization** (`0.00` to `-0.10 dBFS` on **52.6%** of `v4-pro` and **54.4%** of `v4-flash` live clips).
4. **Docs-to-API and cross-product alignment** (silent `[YAWN]` suppression with `warnings: []`, undocumented 4-request concurrency ceiling, and `464`-char Hindi clips exceeding `saaras:v4` sync REST's 30 s limit).

---

## 1. Quantitative Scorecard (57 Live A/B Battles)

| Metric | `bulbul:v4-pro` (Beta) | `bulbul:v4-flash` (Baseline) | Takeaway |
| --- | ---: | ---: | --- |
| **Human Battle Votes (`n=30`)** | **23 (`76.7%`)** | 1 (`3.3%`) | `2` ties · `4` both-fail |
| **Human Drift Loop Votes (`n=3`)** | **3 (`100.0%`)** | 0 (`0.0%`) | `v4-pro` won `b4_t1`, `b4_t2`, `b4_t3` |
| **Latest Human Vote per Core Case** | **12 / 13** (`92.3%`) | 0 / 13 (`0.0%`) | Only `b5_t2` remained `both_fail` |
| **Prism Judge (`n=57`)** | **31 (`54.4%`)** | 11 (`19.3%`) | `14` both-fail · `1` tie |
| **Mean WER (%)** | **40.4%** | 56.5% | `16.1 pp` lower on `v4-pro` |
| **Mean CER (%)** | **30.1%** | 48.6% | `18.5 pp` lower on `v4-pro` |
| **Mean Entity Survival (%)** | 72.0% | 72.0% | Parity across numeric/entity invariants |
| **Mean TTFA (ms)** | 3,439.1 ms | **1,987.9 ms** | `v4-pro` is ~1.7× slower on REST |
| **p50 / p95 TTFA (ms)** | 2,396.0 / 9,403.3 ms | **1,579.1 / 3,747.8 ms** | Pronounced tail spike on `v4-pro` |
| **Mean Real-Time Factor (RTF)** | 0.32 | 0.29 | Both comfortably faster than real-time |
| **HTTP Stream TTFA (`b3_t1`, `mp3`)** | **305.3 ms** | — | **4.9× faster** than `v4-pro` REST (`1,507.7 ms`) |
| **Sample-Level Clipping (`>=3` @ `0.999`)** | 0 / 57 (`0.0%`) | 0 / 57 (`0.0%`) | No sustained hard clipping |
| **Hot Peak (`>= -0.1 dBFS`)** | 30 / 57 (`52.6%`) | 31 / 57 (`54.4%`) | Zero inter-sample headroom |
| **Abrupt Tail Cutoffs** | 0 / 57 (`0.0%`) | 0 / 57 (`0.0%`) | Clean endings across all live clips |

*Note on raw WER/CER figures:* Verbatim STT mode (`b2_t3`, `b5_t2`, `b4_t3`) expands digits and URLs into words (e.g., `"004912"` → `"zero zero four nine one two"`), inflating absolute WER even when spoken accuracy is high. BossBench was subsequently updated with English spoken-word folding, which re-scored Boss 4 `b4_t2` (`75% → 100%`) and `b4_t3` (`0% → 100%`) across all 4 hops for both models while still catching `BUG-818E17CF` (`I F C S P I N`).

---

## 2. Qualitative Synthesis by Boss Category

*Synthesized from structured human listening evaluations, side-by-side Blind A/B reviews, and multi-hop playback across all 5 Boss arenas.*

- **Boss 1 — Code-Mix & Script Hydra:**  
  `bulbul:v4-pro` handled clean conversational Hinglish naturally (`b1_t1`: exact `0.0%` WER). On dense hardware/tech code-mixing (`b1_t2`), **acronym and numeral-language switching remain rough edges**: `v4-pro` spelled `BIOS` letter-by-letter (`B-I-O-S`) rather than saying the word *"bios"*, pronounced `FPS` rigidly, and **both** models switched language mid-phrase on `"Gen 4"` (speaking *"Gen चार"* instead of *"Gen four"*). Unsupported XML/SSML tags injected during early automated prompt generation caused both models to fail catastrophically by pronouncing angle brackets aloud (see `BUG-014F073D`).
- **Boss 2 — Number & Code Guillotine:**  
  On currency/dates (`b2_t1`) and complex railway announcements (`b2_t2`), **`bulbul:v4-pro` sounded noticeably warmer and less robotic** than `bulbul:v4-flash`, with both models delivering accurate content. Spoken normalizations such as `17:45 → 5:45` and `₹1,45,678.50 → ₹1,45,678.5` (plus `तीन → 3` in STT) were judged **natural and desirable** rather than defects, motivating an upgrade to BossBench's evaluator (see Section 4). On dense banking IDs (`b2_t3`), both models preserved the phone number and leading-zero OTP (`004912`) accurately, but `v4-pro` transposed `IFSC SBIN` into `I F C S P I N` (`BUG-818E17CF`).
- **Boss 3 — Expressive Whiplash:**  
  **Strongest category for `bulbul:v4-pro`.** Across all three tiers (`<happy>` + `[LAUGH]`, `<whisper>` → `<fear>` → `<shout>` + `[SIGH]`, and `<sad>` + `[CRY]` + `<confused>` + `[COUGH]` + `<angry>`), listeners judged `bulbul:v4-pro` decisively superior in emotional range, timing, and character believability, whereas `bulbul:v4-flash` sounded flat and synthetic. The lone discrepancy was `[YAWN]` on `b3_t3`, which `v4-pro` silently suppressed without emitting a `warnings[]` entry (`BUG-AB2A8F72`).
- **Boss 4 — Telephone Drift Loop (4 Hops):**  
  `bulbul:v4-pro` won **all 3 Drift evaluations (`b4_t1`, `b4_t2`, `b4_t3`)** by ear. On `b4_t1`, `v4-pro` held a **flat `2.8%` CER across all 4 hops** (`100%` entity survival), whereas `v4-flash` fluctuated `8.3% → 18.1% → 12.5% → 2.8%` (alternating `#` vs. `"hashtag"` and `Aman` vs. `अमन`). On `b4_t2` Hop 2, both models silently dropped `"बजे"` after `"5:45"` before stabilizing. On `b4_t3`, `v4-pro` delivered far more natural, emotive delivery even though `v4-flash` sounded slightly more uniform (albeit robotic).
- **Boss 5 — Boundary & Burst Torture:**  
  On single-word `"हाँ।"` (`b5_t1`), `bulbul:v4-pro` sounded more natural despite excessive duration (`1.84 s` vs. `0.48 s` on `v4-flash`). On `b5_t2` (all-caps + ellipsis + emojis + URL), **both models struggled** and `v4-pro` hallucinated `"WAIT..."` as `"Kamat Marts"` (`BUG-A84BD6CF`). On the `464`-char Hindi story (`b5_t3`), `v4-pro` maintained emotion and naturalness throughout the long utterance cleanly, though its `33.5 s` output exceeded `saaras:v4` sync REST's `30 s` cap (`BUG-74FBC657`).

---

## 3. Prioritized Bug & Regression Tickets (`P1` → `P3`)

### [P1] `BUG-A84BD6CF` — Opening Word Hallucination on All-Caps + Emoji + URL Prompt (`b5_t2`)
- **Category:** Hallucination / Word Corruption · **Battle:** `run_8cf59fec63db` · **Request ID:** `20261224_57b601d3-e380-4f0c-991c-1ff1f9852ae3`
- **Artifact:** `data/audio/0afd8e3a3971d04c350ae6352226fb695c879116b77e4094cb12092b531893f3.wav`
- **Impact:** `bulbul:v4-pro` replaces the opening word `"WAIT..."` with `"Kamat Marts"` while `bulbul:v4-flash` speaks `"Wait"` cleanly.
- **Expected:** `"Wait... seriously?!"` spoken cleanly.
- **Actual (`saaras:v4` verbatim):** `"Kamat Marts seriously check H T T P S colon slash slash sarvam dot a i slash d o c s question mark v equals four right now best release one hundred percent live"`
```bash
curl -X POST https://api.sarvam.ai/text-to-speech \
  --max-time 90 \
  -H "api-subscription-key: $SARVAM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
  "text": "WAIT... seriously?! 🔥🚂 Check https://sarvam.ai/docs?v=4 RIGHT NOW — \"best release\" (100% live)!",
  "language_code": "en-IN",
  "model": "bulbul:v4-pro",
  "speaker": "ojas_en_social",
  "output_audio_codec": "wav",
  "speech_sample_rate": 22050
}'
```

### [P1] `BUG-818E17CF` — Banking Acronym Transposition: `IFSC SBIN` → `IFCS PIN` (`b2_t3`)
- **Category:** Alphanumeric Code / IFSC Precision · **Battle:** `run_7038256f44b9` · **Request ID:** `20261224_838d2e12-6462-4e43-99e3-c9a327f8c9d0`
- **Artifact:** `data/audio/71e7a5ec0d9d383547771feb0951ae6e60abb13aeb0fe24df0f5fefaccddfb43.wav`
- **Impact:** High-risk error for BFSI/payment workflows. `bulbul:v4-pro` transposed `IFSC SBIN` into `"I F C S P I N"` (while reading `98765-43210` and OTP `004912` correctly). `bulbul:v4-flash` pronounced `"I F S C S B I N"` accurately.
```bash
curl -X POST https://api.sarvam.ai/text-to-speech \
  --max-time 90 \
  -H "api-subscription-key: $SARVAM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
  "text": "Dr. R.K. Sharma, St. Xavier'\''s Rd., contact 98765-43210, UPI ID aman.777@okaxis, IFSC SBIN0001234, speed 85.5 km/h, OTP 004912.",
  "language_code": "en-IN",
  "model": "bulbul:v4-pro",
  "speaker": "simran_en_customer",
  "output_audio_codec": "wav",
  "speech_sample_rate": 22050
}'
```

### [P1] `BUG-014F073D` — Unsupported SSML/XML Tags Spoken Literally as `"less than ... greater than"`
- **Category:** Unsupported SSML Tag Handling · **Battles:** `run_6dcb3dc75886`, `run_eb9d698d1b22`
- **Artifact:** `data/audio/e125831edd1884a26e60b1925057bd1161335783d5c87a1dd69f8a2cf7e43255.wav`
- **Impact:** When LLM-generated text includes common SSML wrappers (`<speak>`, `<break/>`, `<lang>`), **both** `bulbul:v4-pro` and `bulbul:v4-flash` read them literally aloud, rendering the audio unusable.
- **Recommendation:** Emit an explicit entry in `response.warnings` when XML/SSML-like markup is detected, and add a bold warning in the quickstart docs (especially relevant when chaining `sarvam-105b` → Bulbul).
```bash
curl -X POST https://api.sarvam.ai/text-to-speech \
  --max-time 90 \
  -H "api-subscription-key: $SARVAM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
  "text": "<speak>भाई, तेरा GPU फिर क्रैश हो गया? <lang-hi> कल AWS पर API और OAuth का sync बहुत स्लो था, <roman>UPI भी फेल मार रहा है यार।</speak>",
  "language_code": "hi-IN",
  "model": "bulbul:v4-pro",
  "speaker": "ishita_enhi_customer_expressive",
  "output_audio_codec": "wav",
  "speech_sample_rate": 22050
}'
```

### [P2] `BUG-4FF2FF16` — Tech Acronym Spelling (`BIOS` / `FPS`) & Mixed-Script Numeral Bleed (`"Gen चार"`) (`b1_t2`)
- **Category:** Code-Mix Acronym & Numeral Pronunciation · **Battle:** `run_eac2260d7b53`
- **Artifact:** `data/audio/b09ac7b7663085287fc15012e10f3cba9c29a955f65e78f569b417d57baf9d9e.wav`
- **Observed:** `bulbul:v4-pro` spelled `BIOS` as `"B-I-O-S"` instead of the natural word *"bios"* and pronounced `FPS` rigidly. Both models localized `"Gen 4"` inconsistently as *"Gen चार"* rather than *"Gen four"*.
```bash
curl -X POST https://api.sarvam.ai/text-to-speech \
  --max-time 90 \
  -H "api-subscription-key: $SARVAM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
  "text": "Mera नया GPU driver install करने के बाद FPS drop हो गया, please BIOS में PCIe Gen 4 check करो और वाराणसी office को update दे दो।",
  "language_code": "hi-IN",
  "model": "bulbul:v4-pro",
  "speaker": "ritu_hi_conversation",
  "output_audio_codec": "wav",
  "speech_sample_rate": 22050
}'
```

### [P2] `BUG-AB2A8F72` — Docs vs. API Discrepancy: `[YAWN]` Silently Suppressed with Empty `warnings: []` (`b3_t3`)
- **Category:** Docs vs. API / Tag Warnings · **Battle:** `run_ed1caf2e6b4c` · **Request ID:** `20261224_0154023d-0457-4ffc-8044-50f79eeed6fb`
- **Artifact:** `data/audio/a56ba75dc7a6b173d9838c902ae85b59bf79e24a8359af73779b7c175a79e890.wav`
- **Observed:** The `bulbul:v4-pro` guide states unsupported tags like `[YAWN]` are spoken aloud and modified/unsupported tags appear in `response.warnings`. In practice, `v4-pro` silently dropped `[YAWN]` with `warnings: []` (while `v4-flash` spelled it in Devanagari as `"ये डब्लू ए एन"`).

### [P2] `BUG-74FBC657` — `464`-Char Hindi Pro Output (`33.5 s`) Exceeds `saaras:v4` Sync REST `30 s` Limit (`b5_t3`)
- **Category:** Cross-Product Limit (`TTS → STT`) · **Battle:** `run_bd5fe1b4a564` · **Request ID:** `20261224_2eae8052-7986-4320-ac28-c14631be1a9c`
- **Artifact:** `data/audio/3b24507d365ef71ddf40d4168bedaf35753987ab72715d918dfe753d04c406b7.wav`
- **Observed:** A `464`-character Hindi story (valid under `v4-pro`'s `500`-char limit) synthesized `33.50 s` of audio (`v4-flash`: `34.84 s`), causing `POST /speech-to-text` to fail with `HTTP 400`.
- **Recommendation:** Document a `~380`-char guideline for keeping Hindi TTS clips under `30 s` when piping into sync Saaras REST.

### [P2] `BUG-AAE9379C` — Zero-Headroom Peak Normalization Across Majority of Live Clips
- **Category:** Audio Mastering / Headroom · **Frequency:** `30 / 57` (`52.6%`) `v4-pro`, `31 / 57` (`54.4%`) `v4-flash`
- **Observed:** Most live `22,050 Hz` WAV clips peak between `0.00 dBFS` and `-0.05 dBFS`. Although sustained sample-level clipping (`>= 3` samples `>= 0.999`) was `0%`, peaking at `0.0 dBFS` leaves no headroom against DAC inter-sample clipping or lossy MP3/Opus transcoding. Recommend targeting `-1.0 dBFS` true peak.

### [P3] `BUG-013C80CA` — REST Latency Tail Spikes up to `11.3 s` (`b4_t3`, `b1_t2`)
- **Category:** Latency Tail Spike · **Request IDs:** `20261224_c1fa60b5-fe53-4288-8ffd-db7214cd713b` (`b4_t3`), `20261224_4050790e-fba8-4de9-aaf8-c463d538df15` (`b1_t2`)
- **Observed:** While median REST TTFA was `2.40 s` (and `/stream` hit `305.3 ms`), `b4_t3` (`105` chars) spiked to **`11,267.8 ms`** (`RTF 0.84`, `4.9×` slower than `v4-flash`) and `b1_t2` (`128` chars) hit **`9,403.3 ms`** (`RTF 0.88`, `6.3×` slower).

### [P3] `BUG-02B7BD17` — Micro-Utterance Duration Drag on Single-Word Hindi (`"हाँ।"`, `b5_t1`)
- **Category:** Micro-Utterance Padding / Drag · **Request ID:** `20261224_16f8a345-0101-449a-b7f6-9b5770298db1`
- **Observed:** For `"हाँ।"` (`4` chars), `bulbul:v4-pro` generated **`1.84 s`** (`1,423.1 ms` TTFA) vs. `bulbul:v4-flash`'s **`0.48 s`** (`414.2 ms` TTFA) — `3.8×` longer for a one-syllable confirmation.

### [P3] `BUG-0CB855CB` — Undocumented Per-Subscription In-Flight Concurrency Cap of `4`
- **Category:** Rate Limit / Concurrency · **Burst Run:** `burst_d6b087a7ff` (`concurrency=5`) · **Request ID:** `20261224_366859dc-da84-458b-b571-5bf08eaec22b`
- **Observed:** `4/5` concurrent `bulbul:v4-pro` requests returned `200 OK` (`p50 = 578.1 ms`, `p95 = 878.2 ms`), while the 5th was fast-rejected in `254.6 ms` with `HTTP 429 rate_limit_exceeded_error`: *"Too many model='bulbul:v4-pro' requests in flight for this subscription. Please retry after a few seconds."* Documenting the exact cap (`4`) will help developers size client semaphores properly.

---

## 4. Developer Experience & Harness Learnings

- **HTTP Streaming Works Out of the Box:** `POST /text-to-speech/stream` (`mp3`) succeeded on `bulbul:v4-pro` with **`305.3 ms` TTFA** (`883.1 ms` total, `x-request-id: 20261224_433501f0-0a42-4c3c-845d-79ad5baf5c84`). Highlighting streaming performance earlier in the Pro guide will help users who hit `2–11 s` REST latency.
- **Exact Docs Alignment Paid Off:** Using raw `httpx` against the preview Fern docs avoided SDK schema mismatches and surfaced critical exact specs (`bulbul:v4-pro`, `saaras:v4`, `sarvam-prism` on `POST /v2/systemone`, `sarvam-105b-conversations` on `POST /v2/chat/completions`, `500`-char tag-inclusive limit, `od-IN` Odia code).
- **Spoken Normalization vs. Naive WER:** Strict string comparison penalized natural spoken improvisations (`17:45 → 5:45`, `145678.50 → 145678.5`, `तीन → 3`, and English verbatim spoken digits). BossBench was upgraded with deterministic equivalence folding **plus** symmetric `sarvam-prism` `improvisation_quality` judging for **both** Baseline and Beta models (zero extra state-token cost).
- **LLM → TTS Pipeline Caution:** When generating test prompts with `sarvam-105b-conversations`, the model defaulted to emitting SSML (`<speak>`, `<break/>`, `<lang>`). Adding an explicit negative constraint plus tag sanitization produced clean, valid `bulbul:v4-pro` scripts reliably. Also, live `sarvam-105b` ignored `reasoning_effort: null` and spent tokens in `reasoning_content`; `sarvam-105b-conversations` returned clean content in `~0.3–2.5 s`.

---

## 5. Summary of Actionable Recommendations for the Sarvam Team

1. **Harden alphanumeric/BFSI acronym reading** (`IFSC`, `SBIN`, `BIOS`, `FPS`) and keep numeral language consistent inside English phrases (`"Gen 4"` → `"Gen four"`).
2. **Guard against opening hallucinations** on uppercase + ellipsis + emoji + URL combinations (`b5_t2`).
3. **Warn or reject unsupported XML/SSML wrappers** in `response.warnings`, and reconcile `[YAWN]` behavior between live API (silent drop) and docs (read aloud).
4. **Master outputs to ~`-1.0 dBFS` true peak** across both `bulbul:v4-pro` and `bulbul:v4-flash` for clean downstream transcoding.
5. **Document the 4-request concurrency ceiling**, **`~380`-char `30 s` Saaras REST guidance**, and **REST p95 tail-latency expectations** (steering latency-sensitive workloads to `POST /text-to-speech/stream`).
