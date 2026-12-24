# Sarvam BossBench

Retro-arcade adversarial QA harness, acoustic DSP analyzer, and blind A/B evaluation suite built to stress-test Sarvam's **`bulbul:v4-pro`** TTS model across **4 Sarvam products**.

- **Challenger (Beta):** `bulbul:v4-pro` (REST + HTTP `/text-to-speech/stream`, 12 emotion/sound tags, 500-char limit)
- **Baseline (Public):** `bulbul:v4-flash` (`bulbul:v3` also supported)
- **Round-Trip STT:** `saaras:v4` (`POST /speech-to-text`, `codemix` & `verbatim` modes)
- **Calibrated Judge:** `sarvam-prism` (`POST /v2/systemone`, `winner` + `needs_human_review` + `beta_intelligibility` + symmetric `improvisation_quality` checks)
- **Chaos Generator, Bug Triager & Report Writer:** `sarvam-105b-conversations` / `sarvam-105b` (`POST /v2/chat/completions`)

---

## Architecture

```mermaid
flowchart LR
    UI["Retro-Arcade UI\n(React + Vite + Canvas)"] --> API["FastAPI Backend\n(Raw httpx + SQLite WAL)"]
    API --> CACHE["SHA-256 Disk Cache\n+ Credit Guard"]
    CACHE --> BETA["bulbul:v4-pro\n(REST / Stream)"]
    CACHE --> BASE["bulbul:v4-flash\n(Baseline)"]
    CACHE --> GEN["sarvam-105b\n(Chaos Gen / Triage / Report)"]
    BETA --> DSP["Local DSP Engine\n(clipping, cutoff, RTF, dBFS)"]
    BASE --> DSP
    BETA --> STT["saaras:v4 STT\n(Round-Trip)"]
    BASE --> STT
    STT --> EVAL["Unicode Text Eval\n(WER/CER, Indic digits, spoken words)"]
    DSP --> PRISM["sarvam-prism\n(POST /v2/systemone)"]
    EVAL --> PRISM
    PRISM --> EXPORT["FEEDBACK.md / HTML / PDF\n($SARVAM_API_KEY sanitized)"]
```

---

## Live Benchmark Highlights (Dec 25, 2026)

Full engineering report & 10 reproducible bug tickets (`P1`–`P3`): **[FEEDBACK.md](FEEDBACK.md)**

| Metric (57 live A/B battles · 75 clips · 207 live calls) | `bulbul:v4-pro` (Beta) | `bulbul:v4-flash` (Baseline) |
| --- | ---: | ---: |
| Human Battle Votes (`n=30`) | **23 (`76.7%`)** | 1 (`3.3%`) |
| Human Drift Loop Votes (`n=3`) | **3 (`100.0%`)** | 0 (`0.0%`) |
| `sarvam-prism` Judge (`n=57`) | **31 (`54.4%`)** | 11 (`19.3%`) |
| Mean WER / CER | **40.4% / 30.1%** | 56.5% / 48.6% |
| Mean / p95 TTFA (REST) | 3,439 / 9,403 ms | **1,988 / 3,748 ms** |
| HTTP Stream TTFA (`b3_t1`, `mp3`) | **305.3 ms** (`4.9×` faster) | — |
| Clipping / Abrupt Tail Cutoffs | `0%` / `0%` | `0%` / `0%` |
| Hot Peak (`>= -0.1 dBFS`) | 30 / 57 (`52.6%`) | 31 / 57 (`54.4%`) |

---

## Features

- **5 Curated Boss Arenas × 3 Chaos Tiers** (`backend/fixtures/bosses.json`, all ≤ 500 chars for `bulbul:v4-pro`)
  1. **Code-Mix & Script Hydra** (Hinglish, Devanagari, tech acronyms)
  2. **Number & Code Guillotine** (₹ lakh/crore decimals, train numbers, IFSC, UPI, leading-zero OTP)
  3. **Expressive Whiplash** (all 12 official `bulbul:v4-pro` emotion/sound tags + `[YAWN]` leak trap)
  4. **Telephone Drift Loop** (4-hop TTS → Saaras STT → TTS curve with real DSP waveforms, compare stats, voting, notes)
  5. **Boundary & Burst Torture** (1-word Hindi, emojis/URLs, 464-char Pro wall, concurrent `asyncio.gather` burst runner)
- **Blind A/B Mode** with randomized side placement, `BETA` / `BASELINE` / `TIE` / **`BOTH FAIL`** votes, and vote-to-reveal.
- **Spoken Equivalence & Symmetric AI Improvisation Judging:** Handles Indic digits (`०-९` ↔ `0-9`), 24h↔12h time (`17:45` ↔ `5:45`), trailing-zero decimals (`145678.50` ↔ `145678.5`), and English verbatim spoken numbers (`"zero zero nine one eight four"` ↔ `009184`), with green highlights on both models.
- **Persistent Inline Listening Notes** stored in SQLite across Battles, Drift sessions, and Bursts, plus **`AI TRIAGE NOTES → BUGS`** (duplicate-safe P0–P3 ticket creation).
- **Custom Sandbox** with all 12 official tags, 20 Pro-compatible voices, 11 languages, pace/pitch/loudness/sample-rate controls, HTTP `/stream` toggle, and **Sarvam-105B Chaos Generator** (SSML-sanitized).
- **AI-Polished Report Exporter:** Generates Markdown, standalone HTML, and print-ready executive PDF with deterministic SQLite stats and `$SARVAM_API_KEY`-sanitized cURL repros.
- **X-Ray Telemetry Drawer:** Raw request JSON, response headers/metadata, full DSP table, and 1-click sanitized cURL copy.

---

## Quickstart

### 1. Install
```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt

cd frontend
npm install && npm run build
cd ..
```

### 2. Configure (Safe Default: `DRY_RUN=true`)
```bash
cp .env.example .env
# Edit .env to set SARVAM_API_KEY and DRY_RUN=false when ready for live API calls
```

### 3. Run
```bash
./start.sh
# Open http://127.0.0.1:8000 (API docs: http://127.0.0.1:8000/docs)
```

### 4. Test
```bash
.venv/bin/pytest -v
```

---

## Security & Credit Guardrails

- `.env` is gitignored and `SARVAM_API_KEY` is never exposed to the frontend, logs, SQLite bug tickets, or exported Markdown/HTML/PDF (always redacted to `$SARVAM_API_KEY`).
- Mock and live responses use **separate SHA-256 cache namespaces**, so `DRY_RUN` fixtures never collide with real API data.
- `MAX_LIVE_API_CALLS` blocks runaway live calls with `HTTP 429 budget_exceeded`.
