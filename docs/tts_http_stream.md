> This page is for Models.

> For clean Markdown of any page, append `.md` to the page URL.
> Before writing code against Sarvam APIs, read the instructions for AI agents (auth header, status codes, model names, Odia codes): https://docs.sarvam.ai/api/developer-tools/build-with-ai.md
> For a section index, append `/llms.txt` to any section URL (for example https://docs.sarvam.ai/api/llms.txt or https://docs.sarvam.ai/voice-agents/llms.txt).
> To search these docs from Claude Code, Cursor or another MCP client, connect to https://docs.sarvam.ai/_mcp/server.

# HTTP streaming API

> POST up to 3,500 characters to /text-to-speech/stream and receive raw audio as it is generated. No WebSocket needed. Bulbul v4 Flash and v3, 8 audio codecs.

`POST /text-to-speech/stream` returns audio as a raw binary stream that starts arriving while the text is still being synthesized. You can save it, pipe it to a player or forward it to a client without waiting for the full file. It needs no WebSocket handshake, config message or connection management.

|                    |                                                     |
| ------------------ | --------------------------------------------------- |
| **Endpoint**       | `POST https://api.sarvam.ai/text-to-speech/stream`  |
| **Auth header**    | `api-subscription-key: <your key>`                  |
| **Max text**       | 3,500 characters per request (`bulbul:v4-pro`: 500) |
| **Default output** | MP3, 128k bitrate, 22,050 Hz                        |
| **Response**       | Raw audio bytes, not JSON and not base64            |

Typical uses are server-side audio generation, proxying audio to a web or mobile client, batch jobs, and serverless or edge runtimes where WebSockets are not available.

## HTTP stream or WebSocket

|                      | HTTP Stream                       | WebSocket                               |
| -------------------- | --------------------------------- | --------------------------------------- |
| Protocol             | One `POST` per request            | Persistent connection                   |
| Setup                | None                              | Handshake, then a config message        |
| Texts per connection | One                               | Many                                    |
| Max text             | 3,500 characters                  | 2,500 characters per message            |
| Audio output         | Raw binary stream                 | JSON messages with base64 audio         |
| Best for             | One-shot generation and pipelines | Voice agents streaming text from an LLM |

Choose HTTP Stream when you already have the full text. Choose [WebSocket](/api/api-guides-tutorials/text-to-speech/streaming-api/web-socket) when text arrives incrementally or you send many utterances on one connection. For a three-way comparison including REST, see [Which API to use](/api/api-guides-tutorials/text-to-speech/which-api-to-use).

## Quickstart

Set your API key as the `SARVAM_API_KEY` environment variable, then run one of these. Each writes the streamed audio to `output.mp3`.

#### Python

```python
import os
from sarvamai import SarvamAI

client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"])

with open("output.mp3", "wb") as f:
    for chunk in client.text_to_speech.convert_stream(
        text="नमस्ते! Sarvam AI में आपका स्वागत है।",
        language_code="hi-IN",
        model="bulbul:v4-flash",
        speaker="simran_en_customer",
        output_audio_codec="mp3",
    ):
        f.write(chunk)
```

#### JavaScript

```javascript
import { SarvamAIClient } from "sarvamai";
import { createWriteStream } from "fs";
import { Readable } from "stream";
import { pipeline } from "stream/promises";

const client = new SarvamAIClient({
  apiSubscriptionKey: process.env.SARVAM_API_KEY,
});

const response = await client.textToSpeech.convertStream({
  text: "नमस्ते! Sarvam AI में आपका स्वागत है।",
  language_code: "hi-IN",
  model: "bulbul:v4-flash",
  speaker: "simran_en_customer",
  output_audio_codec: "mp3",
});

await pipeline(Readable.fromWeb(response.stream()), createWriteStream("output.mp3"));
```

#### cURL

```bash
curl -s -X POST https://api.sarvam.ai/text-to-speech/stream \
  -H "api-subscription-key: $SARVAM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "नमस्ते! Sarvam AI में आपका स्वागत है।",
    "language_code": "hi-IN",
    "model": "bulbul:v4-flash",
    "speaker": "simran_en_customer",
    "output_audio_codec": "mp3"
  }' --output output.mp3
```

> **Note**
>
> Always pass `speaker` explicitly. The Python SDK's default speaker is not valid for current models, and the API default depends on `model`.

To play audio as it arrives, pipe the response into a player. This needs [ffmpeg](https://ffmpeg.org/) installed.

```bash
curl -sN -X POST https://api.sarvam.ai/text-to-speech/stream \
  -H "api-subscription-key: $SARVAM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "This is a live playback test.",
    "language_code": "en-IN",
    "model": "bulbul:v4-flash",
    "speaker": "simran_en_customer"
  }' | ffplay -nodisp -autoexit -
```

## Request parameters

| Parameter                 | Type    | Required | Default            | Description                                                                                                                                                                                |
| ------------------------- | ------- | -------- | ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `text`                    | string  | Yes      | none               | Text to convert. 1 to 3,500 characters (`bulbul:v4-pro`: 500). Code-mixed text is supported.                                                                                               |
| `language_code`           | string  | No       | `en-IN`            | BCP-47 code: `hi-IN`, `bn-IN`, `ta-IN`, `te-IN`, `gu-IN`, `kn-IN`, `ml-IN`, `mr-IN`, `pa-IN`, `od-IN`, `en-IN`                                                                             |
| `model`                   | string  | No       | `bulbul:v3`        | `bulbul:v4-flash`, `bulbul:v4-pro` ([limited access](/api/api-guides-tutorials/text-to-speech/bulbul-v4-pro)) or `bulbul:v3`                                                               |
| `speaker`                 | string  | No       | Depends on `model` | `shubh_enhi_ads` for `bulbul:v4-flash`, `shubh_en_narration_gentle` for `bulbul:v4-pro`, `shubh` for `bulbul:v3`. See [Voices](/api/api-guides-tutorials/text-to-speech/voices).           |
| `output_audio_codec`      | string  | No       | `mp3`              | `mp3`, `wav`, `aac`, `flac`, `linear16`, `mulaw`, `alaw`, `opus`                                                                                                                           |
| `output_audio_bitrate`    | string  | No       | `128k`             | `32k`, `64k`, `96k`, `128k`, `192k`                                                                                                                                                        |
| `speech_sample_rate`      | integer | No       | `22050`            | Output sample rate in Hz: `8000`, `16000`, `22050`, `24000`                                                                                                                                |
| `pace`                    | number  | No       | `1.0`              | Speed relative to the voice's default, `0.5`–`2.0`. See [How pace works with each voice](/api/api-guides-tutorials/text-to-speech/how-to/adjust-the-speed#how-pace-works-with-each-voice). |
| `pitch`                   | number  | No       | `0.0`              | Pitch shift, `-0.5`–`0.5`                                                                                                                                                                  |
| `loudness`                | number  | No       | `1.0`              | Volume multiplier, `0.1`–`2.5`                                                                                                                                                             |
| `temperature`             | number  | No       | `0.6`              | Expressiveness, `0.01`–`1.0`. No effect on `bulbul:v4-pro`                                                                                                                                 |
| `enable_preprocessing`    | boolean | No       | `false`            | Normalize English words and numbers before synthesis                                                                                                                                       |
| `dict_id`                 | string  | No       | none               | ID of a [pronunciation dictionary](/api/api-guides-tutorials/text-to-speech/pronunciation-dictionary) (format `p_xxxxxxxx`)                                                                |
| `enable_cached_responses` | boolean | No       | `false`            | Enable response caching (beta)                                                                                                                                                             |

> **Note**
>
> Streaming supports sample rates up to 24,000 Hz only. `32000`, `44100` and `48000` are available on the [REST API](/api/api-guides-tutorials/text-to-speech/rest-api) and return a 400 here. `opus` fails with a 400 at the default 22,050 Hz, so set `speech_sample_rate` to `8000`, `16000` or `24000` when you use it. Unknown request fields are ignored without an error.

## Response

The body is raw audio in the codec you requested, sent with chunked transfer. It is not JSON and not base64, so write the bytes straight to a file or a player. Unlike the [REST API](/api/api-guides-tutorials/text-to-speech/rest-api), nothing needs decoding.

| `output_audio_codec` | `Content-Type`               |
| -------------------- | ---------------------------- |
| `mp3`                | `audio/mpeg`                 |
| `wav`                | `audio/wav`                  |
| `aac`                | `audio/aac`                  |
| `flac`               | `audio/flac`                 |
| `linear16`           | `audio/pcm`                  |
| `mulaw`              | `audio/mulaw`                |
| `alaw`               | `audio/alaw`                 |
| `opus`               | `audio/opus` (Ogg container) |

## Use a pronunciation dictionary

Pass `dict_id` to apply your custom pronunciations while streaming. Replace `p_5cb7faa6` with the ID of a dictionary you created. An unknown `dict_id` returns a `500` ("error preprocessing input text") on this endpoint, where the REST API returns a `404`, so confirm the ID exists first.

#### Python

```python
import os
from sarvamai import SarvamAI

client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"])

with open("output.mp3", "wb") as f:
    for chunk in client.text_to_speech.convert_stream(
        text="NEFT ट्रांसफर करें और KYC पूरा करें।",
        language_code="hi-IN",
        model="bulbul:v4-flash",
        speaker="simran_en_customer",
        dict_id="p_5cb7faa6",
    ):
        f.write(chunk)
```

#### JavaScript

```javascript
import { SarvamAIClient } from "sarvamai";
import { createWriteStream } from "fs";
import { Readable } from "stream";
import { pipeline } from "stream/promises";

const client = new SarvamAIClient({
  apiSubscriptionKey: process.env.SARVAM_API_KEY,
});

const response = await client.textToSpeech.convertStream({
  text: "NEFT ट्रांसफर करें और KYC पूरा करें।",
  language_code: "hi-IN",
  model: "bulbul:v4-flash",
  speaker: "simran_en_customer",
  dict_id: "p_5cb7faa6",
});

await pipeline(Readable.fromWeb(response.stream()), createWriteStream("output.mp3"));
```

#### cURL

```bash
curl -s -X POST https://api.sarvam.ai/text-to-speech/stream \
  -H "api-subscription-key: $SARVAM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "NEFT ट्रांसफर करें और KYC पूरा करें।",
    "language_code": "hi-IN",
    "model": "bulbul:v4-flash",
    "speaker": "simran_en_customer",
    "dict_id": "p_5cb7faa6"
  }' --output output.mp3
```

See the [Pronunciation Dictionary guide](/api/api-guides-tutorials/text-to-speech/pronunciation-dictionary) to create a dictionary.

## Errors

Validation errors are returned as JSON, not audio. Check the status code before you treat the body as audio.

```json
{
  "error": {
    "message": "Speaker 'nope' is not recognized. Available speakers for bulbul:v3 are: aditya, ritu, ...",
    "code": "invalid_request_error",
    "request_id": "20261119_b6eb57d5-a8fd-40af-9009-08e0a9eb4916"
  }
}
```

| Status | Cause                                                         | Fix                                                                                         |
| ------ | ------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| `400`  | `text` is longer than 3,500 characters (`bulbul:v4-pro`: 500) | Split the text and send several requests                                                    |
| `400`  | `speaker` does not belong to `model`                          | The error message lists the valid speakers for that model                                   |
| `400`  | Invalid `language_code`                                       | The error message lists the valid codes                                                     |
| `400`  | Unsupported `speech_sample_rate`, or `opus` at 22,050 Hz      | Use a rate from the parameter table                                                         |
| `400`  | Streaming is not enabled for your account on `bulbul:v4-pro`  | Ask your Sarvam contact, or use the REST API                                                |
| `403`  | Invalid or missing API key                                    | Check the `api-subscription-key` header                                                     |
| `422`  | `bulbul:v4-pro` is not enabled for your account               | Ask your Sarvam contact for access                                                          |
| `429`  | Rate limit exceeded                                           | Wait and retry with backoff. See [Credits & Rate Limits](/api/getting-started/rate-limits). |

The full code table and SDK exception reference are on [Errors & Troubleshooting](/api/getting-started/errors-troubleshooting).

#### Python

```python
import os
from sarvamai import SarvamAI
from sarvamai.core.api_error import ApiError

client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"])

try:
    with open("output.mp3", "wb") as f:
        for chunk in client.text_to_speech.convert_stream(
            text="Hello from Sarvam AI!",
            language_code="en-IN",
            model="bulbul:v4-flash",
            speaker="simran_en_customer",
        ):
            f.write(chunk)
except ApiError as e:
    print(f"Error {e.status_code}: {e.body}")
```

#### cURL

```bash
# 200 means the file is audio. Anything else means the file holds a JSON error.
curl -s -o output.mp3 -w "%{http_code}\n" -X POST \
  https://api.sarvam.ai/text-to-speech/stream \
  -H "api-subscription-key: $SARVAM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Hello from Sarvam AI!",
    "language_code": "en-IN",
    "model": "bulbul:v4-flash",
    "speaker": "simran_en_customer"
  }'
```

> **Note**
>
> See the [API Reference](/api-reference/text-to-speech/convert-stream) for the full endpoint spec.

> **Note**
>
> Need help? Reach out on [Discord](https://discord.com/invite/5rAsykttcs).