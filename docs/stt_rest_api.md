> This page is for Models.

> For clean Markdown of any page, append `.md` to the page URL.
> Before writing code against Sarvam APIs, read the instructions for AI agents (auth header, status codes, model names, Odia codes): https://docs.sarvam.ai/api/developer-tools/build-with-ai.md
> For a section index, append `/llms.txt` to any section URL (for example https://docs.sarvam.ai/api/llms.txt or https://docs.sarvam.ai/voice-agents/llms.txt).
> To search these docs from Claude Code, Cursor or another MCP client, connect to https://docs.sarvam.ai/_mcp/server.

# Speech-to-text REST API

> Process short audio files synchronously with immediate response. Instant transcription and translation for quick audio processing with multiple format support.

Send an audio file, get the transcript back in the same HTTP response. Use it for short clips, voice commands, and quick testing. For anything longer than 30 seconds, use the [Batch API](/api/api-guides-tutorials/speech-to-text/batch-api).

|                   |                                                                     |
| ----------------- | ------------------------------------------------------------------- |
| **Endpoint**      | `POST https://api.sarvam.ai/speech-to-text` (`multipart/form-data`) |
| **Max duration**  | 30 seconds per request                                              |
| **Formats**       | WAV, MP3, AAC, FLAC, OGG/Opus, M4A/MP4, AIFF, AMR, WMA, WebM        |
| **Auth**          | `api-subscription-key` header                                       |
| **Default model** | `saaras:v4`                                                         |

> **Tip**
>
> Not sure whether to use REST, Batch, or Streaming? See [Which API to Use](/api/api-guides-tutorials/speech-to-text/which-api-to-use) for a side-by-side comparison of limits, latency, and features.

## Saaras: State-of-the-art speech recognition (recommended)

Saaras is our state-of-the-art speech recognition family with flexible output formats. It supports multiple modes for different use cases: transcribe, translate, verbatim, transliterate, and codemix.

> **Note**
>
> **Saaras v4** is the default model and the one to use for new integrations. It adds Global English support and keyterm prompting. Saaras v3 is legacy; always set `model="saaras:v4"`. [Learn more about Saaras](/api/api-guides-tutorials/models/saaras).

### Output modes

| Mode                   | Description                                     |
| ---------------------- | ----------------------------------------------- |
| `transcribe` (default) | Standard transcription in the original language |
| `translate`            | Translates speech to English                    |
| `verbatim`             | Exact word-for-word transcription               |
| `translit`             | Romanization to Latin script                    |
| `codemix`              | Code-mixed text output                          |

### Code examples

The examples below use `saaras:v4`, the default model. Pass `keyterms` to bias recognition toward specific names, places, brands, or technical terms.

#### Python

```python
import os
from sarvamai import SarvamAI

client = SarvamAI(
    api_subscription_key=os.environ["SARVAM_API_KEY"],
)

# Transcribe mode (default)
response = client.speech_to_text.transcribe(
    file=open("audio.wav", "rb"),
    model="saaras:v4",
    mode="transcribe",  # or "translate", "verbatim", "translit", "codemix"
    keyterms=["Sarvam", "New Delhi", "Vistaar"]  # optional, up to 50 terms
)

print(response)
```

#### JavaScript

```javascript
import {SarvamAIClient} from "sarvamai";
import fs from 'fs';

const client = new SarvamAIClient({
    apiSubscriptionKey: process.env.SARVAM_API_KEY
});

const audioFile = fs.createReadStream("recording.wav");

const response = await client.speechToText.transcribe({
    file: audioFile,
    model: "saaras:v4",
    mode: "transcribe",  // or "translate", "verbatim", "translit", "codemix"
    keyterms: ["Sarvam", "New Delhi", "Vistaar"]  // optional, up to 50 terms
});

console.log(response);
```

#### cURL

```bash
curl -X POST https://api.sarvam.ai/speech-to-text \
  -H "api-subscription-key: $SARVAM_API_KEY" \
  -H "Content-Type: multipart/form-data" \
  -F model="saaras:v4" \
  -F mode="transcribe" \
  -F 'keyterms=["Sarvam","New Delhi","Vistaar"]' \
  -F file=@file.wav
```

> **Note**
>
> `keyterms` is supported only on `saaras:v4`. Up to 50 terms, 64 characters each. See [Keyterm Prompting](/api/api-guides-tutorials/speech-to-text/how-to/keyterms).

> **Note**
>
> Check out our detailed [API Reference](/api-reference/speech-to-text/transcribe)
> to explore all available options.

## Preparing your audio

Most failed STT requests are caused by the audio itself, not the API call. Run through this checklist before uploading:

| Check              | Recommendation                                                                                                                                                                                                      |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Duration**       | The sync REST API accepts up to **30 seconds** per request. For longer files, use the [Batch API](/api/api-guides-tutorials/speech-to-text/batch-api) (up to 2 hours per file) or split the audio into ≤30s chunks. |
| **Sample rate**    | **16 kHz** is recommended. **8 kHz telephony audio** (IVR, call recordings) is fully supported, no need to upsample.                                                                                                |
| **Channels**       | Use **mono**. For stereo telephony recordings with one speaker per channel, split the channels and transcribe each separately to keep speakers separated.                                                           |
| **Format**         | WAV, MP3, AAC, FLAC, OGG/Opus, M4A/MP4, AIFF, AMR, WMA, or WebM. Prefer WAV (16-bit PCM) when you control the recording.                                                                                            |
| **File integrity** | Verify the file exists and is non-empty before uploading (`file.size > 0` in browsers). Pass a **file object**, not a path string, e.g. `file=open("audio.wav", "rb")` in Python.                                   |

> **Tip**
>
> Need Saaras v4 to recognize specific names, places, brands, or technical terms? Pass a `keyterms` list to bias recognition. See [Keyterm Prompting](/api/api-guides-tutorials/speech-to-text/how-to/keyterms).

---

## Legacy model (deprecated)

> **Warning**
>
> **The model below is deprecated. Do not use it.** Use **Saaras v4** instead.

### Saaras v2.5 (speech-to-text-translate endpoint)

Saaras v2.5 was served by the separate `/speech-to-text-translate` endpoint, which translates speech directly to English. It is deprecated. To translate speech to English, use [Saaras v4](/api/api-guides-tutorials/models/saaras) with `mode="translate"` on `/speech-to-text` (see the [code examples above](#code-examples)).

## API response format

### Speech to text transcription response

| Field                  | Type   | Description                                                                                                                                                                                                         |
| ---------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `request_id`           | string | Unique identifier for the request                                                                                                                                                                                   |
| `transcript`           | string | The transcribed text from the audio file                                                                                                                                                                            |
| `language_code`        | string | BCP-47 language code of the detected language (e.g., `hi-IN`). Returns `null` if no language is detected                                                                                                            |
| `language_probability` | number | Confidence of the language detection, from `0` to `1`. Returned only when the language is auto-detected; left out when you set `language_code`                                                                      |
| `words`                | array  | Present only when `timestamp_granularity` is `word` (`saaras:v4` only). One `{text, start, end}` entry per word. See [Word-Level Timestamps](/api/api-guides-tutorials/speech-to-text/how-to/word-level-timestamps) |
| `segments`             | array  | Present only when `timestamp_granularity` is `segment`. One `{text, start, end}` entry per chunk of audio; a REST request usually returns one segment covering the whole clip                                       |
| `timestamps`           | object | Older segment-level format, present only when `with_timestamps` is `true`. Will be deprecated soon; use `timestamp_granularity` instead                                                                             |

```json
{
  "request_id": "20241115_12345678-1234-5678-1234-567812345678",
  "transcript": "नमस्ते, आप कैसे हैं?",
  "language_code": "hi-IN",
  "language_probability": 1.0
}
```

### Speech to text translation response

| Field                  | Type   | Description                                           |
| ---------------------- | ------ | ----------------------------------------------------- |
| `request_id`           | string | Unique identifier for the request                     |
| `transcript`           | string | Translated text in English                            |
| `language_code`        | string | BCP-47 code of the detected source language           |
| `language_probability` | number | Confidence of the language detection, from `0` to `1` |

This endpoint has no `language_code` parameter: it always auto-detects the source language and returns the detected code. See [Language codes](/api/api-guides-tutorials/speech-to-text/how-to/specify-language-codes) for the full list.

```json
{
  "request_id": "20241115_12345678-1234-5678-1234-567812345678",
  "transcript": "Hello, how are you?",
  "language_code": "hi-IN",
  "language_probability": 1.0
}
```

## Error responses

Errors return a JSON object with an `error` field (`message`, `code`, `request_id`). The exception is a request for a deprecated model, or for a model this endpoint doesn't support (for example a realtime-only model), which returns `400` with a `{"detail": "..."}` body instead. The full error-code table, retry guidance, and SDK exception reference live on the central [Errors & Troubleshooting](/api/getting-started/errors-troubleshooting) page.

Errors specific to this endpoint:

| HTTP Status | Error Code              | When This Happens                                                                                                                      | What To Do                                                                                                                    |
| ----------- | ----------------------- | -------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| `400`       | `invalid_request_error` | `Audio duration exceeds the maximum limit of 30 seconds`                                                                               | Use the [Batch API](/api/api-guides-tutorials/speech-to-text/batch-api), or split the audio into chunks of 30 seconds or less |
| `400`       | `invalid_request_error` | `Failed to read the file, please check the audio format` (empty, truncated, or corrupt file)                                           | Check the file plays locally and is non-empty                                                                                 |
| `400`       | `invalid_request_error` | `Invalid file type: ...`                                                                                                               | Send one of the supported formats and set the correct content type on the file part                                           |
| `400`       | `invalid_request_error` | Invalid `model`, `mode`, or `language_code`, or `keyterms` used with a model other than `saaras:v4` (max 50 terms, 64 characters each) | Fix the parameter named in the error message                                                                                  |
| `403`       | `invalid_api_key_error` | Missing or invalid `api-subscription-key`                                                                                              | Check the key in the [dashboard](https://indus.sarvam.ai/key-management?ref=docs)                                             |

#### Error handling code example

```python
import os
from sarvamai import SarvamAI
from sarvamai.core.api_error import ApiError

client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"])

try:
    response = client.speech_to_text.transcribe(
        file=open("audio.wav", "rb"),
        model="saaras:v4",
        mode="transcribe"
    )
    print(response.transcript)
except ApiError as e:
    if e.status_code == 400:
        print(f"Bad request: {e.body}")
    elif e.status_code == 403:
        print("Invalid API key. Check your credentials.")
    elif e.status_code == 429:
        print("Rate limit exceeded. Wait and retry.")
    elif e.status_code == 503:
        print("Service overloaded. Retry with backoff.")
    else:
        print(f"Error {e.status_code}: {e.body}")
```

## Next steps

#### [Keyterm prompting](/api/api-guides-tutorials/speech-to-text/how-to/keyterms)

Bias recognition toward names, brands, and technical terms.

#### [Batch API](/api/api-guides-tutorials/speech-to-text/batch-api)

Files up to 2 hours, with diarization and timestamps.

#### [Realtime streaming](/api/api-guides-tutorials/speech-to-text/realtime-streaming)

Live transcripts over WebSocket for voice agents.

#### [Errors & troubleshooting](/api/getting-started/errors-troubleshooting)

Full error-code table and retry guidance.

> **Note**
>
> Need help? Ask on [Discord](https://discord.com/invite/5rAsykttcs).