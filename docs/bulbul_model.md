> This page is for Models.

> For clean Markdown of any page, append `.md` to the page URL.
> Before writing code against Sarvam APIs, read the instructions for AI agents (auth header, status codes, model names, Odia codes): https://docs.sarvam.ai/api/developer-tools/build-with-ai.md
> For a section index, append `/llms.txt` to any section URL (for example https://docs.sarvam.ai/api/llms.txt or https://docs.sarvam.ai/voice-agents/llms.txt).
> To search these docs from Claude Code, Cursor or another MCP client, connect to https://docs.sarvam.ai/_mcp/server.

# Bulbul

> Bulbul v4 Flash (latest) and Bulbul v3: text-to-speech for 11 Indian languages with 200+ persona voices, voice controls, and REST, streaming and WebSocket APIs.

Bulbul v4 Flash is our latest text-to-speech model. It offers 200+ persona voices and uses the same API contract as Bulbul v3. Bulbul v3 remains the API default when `model` is omitted and offers 30+ classic speaker names. Both accept up to 2500 characters per request.

[Bulbul v4 Pro](#bulbul-v4-pro) is the expressive model, for recorded content such as stories, ads and voice-overs. It is in limited access.

## At a glance

|                       |                                                                                                                                                                                                                                 |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Model ID**          | `bulbul:v4-flash` (latest, recommended for new integrations), `bulbul:v3` (API default when `model` is omitted), `bulbul:v4-pro` (expressive, limited access)                                                                   |
| **What it does**      | Converts text into natural speech in 11 languages, with control over pace, pitch, loudness and temperature                                                                                                                      |
| **Languages**         | 11 (10 Indian + English), [full list](#language-support)                                                                                                                                                                        |
| **APIs**              | [REST](/api/api-guides-tutorials/text-to-speech/rest-api), [HTTP streaming](/api/api-guides-tutorials/text-to-speech/streaming-api/http-stream), [WebSocket](/api/api-guides-tutorials/text-to-speech/streaming-api/web-socket) |
| **Input limits**      | 2,500 characters per REST request, 3,500 per HTTP stream request, 2,500 per WebSocket message; [all limits](#limits-and-defaults)                                                                                               |
| **Pricing**           | [Pricing page](/api/getting-started/pricing)                                                                                                                                                                                    |
| **Best for**          | Voice agents, IVR prompts, narration and audio content                                                                                                                                                                          |
| **Known limitations** | [See below](#known-limitations)                                                                                                                                                                                                 |

## Bulbul v4 Flash vs v3

|                     | Bulbul v4 Flash                                                                                                                         | Bulbul v3                        |
| ------------------- | --------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------- |
| **Status**          | Latest, recommended for new integrations                                                                                                | API default when `model` omitted |
| **Speaker voices**  | 200+ persona voices, organised by language and style ([browse](/api/api-guides-tutorials/text-to-speech/voices#bulbul-v4-flash-voices)) | 37 named speakers                |
| **Default speaker** | `shubh_enhi_ads`                                                                                                                        | `shubh`                          |
| **Languages**       | 11, with dedicated personas for each ([details](#language-support))                                                                     | 11                               |

> **Tip**
>
> To use Bulbul v4 Flash, set `model="bulbul:v4-flash"` and pick a `speaker` from the [voice catalog](/api/api-guides-tutorials/text-to-speech/voices#bulbul-v4-flash-voices). Everything else in your request stays the same.

## Bulbul v4 Pro

Bulbul v4 Pro (`bulbul:v4-pro`) performs a script instead of only reading it. Add emotion tags such as `<happy>` and sound tags such as `[LAUGH]` to the text. It uses the same request format as v4 Flash, with these differences:

|                                | Bulbul v4 Pro                                                                                                               | Bulbul v4 Flash                                          |
| ------------------------------ | --------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------- |
| **Best for**                   | Recorded content: stories, audiobooks, ads, voice-overs, characters                                                         | Live voice agents and other cases that need a fast reply |
| **Emotion and sound tags**     | 12 tags                                                                                                                     | Not supported                                            |
| **APIs**                       | REST and HTTP stream                                                                                                        | REST, HTTP stream and WebSocket                          |
| **Max characters per request** | 500, tags included                                                                                                          | 2,500 on REST, 3,500 on HTTP stream                      |
| **Voices**                     | The v4 Flash voice IDs, except the 39 voices added in December 2026                                                         | 200+ persona voices                                      |
| **`temperature`**              | No effect; use tags                                                                                                         | 0.01 to 1.0                                              |
| **Access**                     | Limited: ask your Sarvam contact                                                                                            | Open                                                     |
| **SDK version**                | [Alpha](/api/api-guides-tutorials/text-to-speech/bulbul-v4-pro#install-the-sdk): Python 0.1.54a1, JavaScript 1.1.27-alpha.1 | Latest stable                                            |

For tags, samples and voices by use case, see the [Bulbul v4 Pro guide](/api/api-guides-tutorials/text-to-speech/bulbul-v4-pro).

## Key features

#### Large voice catalog

200+ persona voices on `bulbul:v4-flash`, organised by language and style (for example `simran_en_customer`, `ishita_hi_devotional`). `bulbul:v3` offers 30+ named speakers such as Shubh, Ritu and Simran.

#### Indian languages and code-mixing

Speak 11 languages (10 Indian languages and English) using BCP-47 language codes. Handles code-mixed text such as Hindi with English. The language code guides the text normalization applied before synthesis.

#### Voice controls

Tune delivery with `pace` (0.5 to 2.0), `pitch` (-0.5 to 0.5), `loudness` (0.1 to 2.5) and `temperature` (0.01 to 1.0). All four work on both models.

#### Pronunciation dictionaries

Pass a `dict_id` to control how brand names, acronyms and domain terms are spoken. Supported on both models.

#### Flexible audio output

Choose from `wav`, `mp3`, `aac`, `flac`, `linear16`, `mulaw` and `alaw` (`opus` at supported sample rates). Sample rates run from 8 kHz for telephony up to 48 kHz on REST, and up to 24 kHz on streaming.

#### REST, streaming and WebSocket

Send up to 2,500 characters per REST request or WebSocket text message, and up to 3,500 characters per HTTP streaming request. The limits are the same on both models.

## Language support

All Bulbul models accept the same 11 languages, set with the `language_code` parameter. Bulbul v4 Flash has dedicated personas for every one of them. The language code selects the language of the text.

| Language         | Code    | `bulbul:v3` | `bulbul:v4-flash`  |
| ---------------- | ------- | ----------- | ------------------ |
| Hindi            | `hi-IN` | Yes         | Dedicated personas |
| English (Indian) | `en-IN` | Yes         | Dedicated personas |
| Bengali          | `bn-IN` | Yes         | Dedicated personas |
| Gujarati         | `gu-IN` | Yes         | Dedicated personas |
| Kannada          | `kn-IN` | Yes         | Dedicated personas |
| Marathi          | `mr-IN` | Yes         | Dedicated personas |
| Punjabi          | `pa-IN` | Yes         | Dedicated personas |
| Tamil            | `ta-IN` | Yes         | Dedicated personas |
| Telugu           | `te-IN` | Yes         | Dedicated personas |
| Malayalam        | `ml-IN` | Yes         | Dedicated personas |
| Odia             | `od-IN` | Yes         | Dedicated personas |

> **Tip**
>
> Bulbul reads code-mixed text such as Hindi with English words. Write Indic words in their native script (for example `आपका order confirm हो गया है`) for the best quality.

## Available speakers

### Bulbul v3

Bulbul v3 has 37 named speakers. `shubh` is the default.

`shubh`, `aditya`, `ritu`, `priya`, `neha`, `rahul`, `pooja`, `rohan`, `simran`, `kavya`, `amit`, `dev`, `ishita`, `shreya`, `ratan`, `varun`, `manan`, `sumit`, `roopa`, `kabir`, `aayan`, `ashutosh`, `advait`, `anand`, `tanya`, `tarun`, `sunny`, `mani`, `gokul`, `vijay`, `shruti`, `suhani`, `mohit`, `kavitha`, `rehan`, `soham`, `rupali`

### Bulbul v4 Flash

Bulbul v4 Flash has 200+ persona voices. A persona ID has three parts: a voice name, a language tag, and a style.

| Part         | Examples                                                                  | Meaning                                                                        |
| ------------ | ------------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| Name         | `simran`, `ishita`, `shubh`                                               | The voice. One name can have several personas.                                 |
| Language tag | `hi`, `en`, `bn`, `ta`, `enhi`                                            | The language the persona is built for. `enhi` is English and Hindi code-mixed. |
| Style        | `conversational`, `customer`, `narration`, `ads`, `devotional`, `banking` | The delivery and use case.                                                     |

For example, `simran_en_customer` is Simran speaking English in a customer-care style. Browse every persona, with audio samples, on the [Voices page](/api/api-guides-tutorials/text-to-speech/voices#bulbul-v4-flash-voices).

> **Note**
>
> If you omit `speaker` on `bulbul:v4-flash`, the default is `shubh_enhi_ads`. Names from `bulbul:v3` such as `shubh` are not valid on v4 Flash, and v4 persona IDs are not valid on v3. Using the wrong one returns a `400` that lists the speakers the model accepts.

## Quickstart

#### Basic usage

Convert text to speech with Bulbul v4 Flash, recommended for new integrations.

#### Python

```python
from sarvamai import SarvamAI
from sarvamai.play import play, save

client = SarvamAI(
    api_subscription_key="YOUR_SARVAM_API_KEY"
)

response = client.text_to_speech.convert(
    text="Hello, how are you today?",
    language_code="en-IN",
    model="bulbul:v4-flash",
    speaker="simran_en_customer",
)

# Play the audio
play(response)

# Save the response to a file
save(response, "output.wav")
```

#### JavaScript

```javascript
import { SarvamAIClient } from "sarvamai";

const client = new SarvamAIClient({
  apiSubscriptionKey: 'YOUR_SARVAM_API_KEY'
});

async function main() {
  const response = await client.textToSpeech.convert({
    text: 'Hello, how are you today?',
    language_code: 'en-IN',
    model: 'bulbul:v4-flash',
    speaker: 'simran_en_customer',
  });

  console.log(response);
}

main();
```

#### cURL

```bash
curl -X POST https://api.sarvam.ai/text-to-speech \
  -H "api-subscription-key: <YOUR_SARVAM_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Welcome to Sarvam AI!",
    "language_code": "en-IN",
    "model": "bulbul:v4-flash",
    "speaker": "simran_en_customer"
  }' | jq -r '.audios[0]' | base64 --decode > output.wav
```

> **Note**
>
> The response is JSON with a `request_id` and an `audios` array. Each item is base64-encoded audio, WAV by default, so decode it before playing. The SDK's `save()` helper does this for you.

#### Speaker selection

On **bulbul:v4-flash**, pick a persona ID from the [v4 catalog](/api/api-guides-tutorials/text-to-speech/voices#bulbul-v4-flash-voices). For **bulbul:v3**, use short names such as `priya` or `shubh`.

#### Python

```python
from sarvamai import SarvamAI

client = SarvamAI(
    api_subscription_key="YOUR_SARVAM_API_KEY"
)

# Select a specific speaker
response = client.text_to_speech.convert(
    text="Hello, how are you today?",
    language_code="en-IN",
    model="bulbul:v4-flash",
    speaker="simran_en_customer",  # v4 persona ID; for v3 use short names like priya, shubh
)

print(response)
```

#### JavaScript

```javascript
import { SarvamAIClient } from "sarvamai";

const client = new SarvamAIClient({
  apiSubscriptionKey: 'YOUR_SARVAM_API_KEY'
});

async function main() {
  // Select a specific speaker
  const response = await client.textToSpeech.convert({
    text: 'Hello, how are you today?',
    language_code: 'en-IN',
    model: 'bulbul:v4-flash',
    speaker: 'simran_en_customer'
  });

  console.log(response);
}

main();
```

#### cURL

```bash
curl -X POST https://api.sarvam.ai/text-to-speech \
  -H "api-subscription-key: <YOUR_SARVAM_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Welcome to Sarvam AI!",
    "language_code": "en-IN",
    "model": "bulbul:v4-flash",
    "speaker": "simran_en_customer"
  }'
```

#### Sample rate control

Choose the audio quality that best fits your needs. Omitted `speech_sample_rate` → 22050 Hz output for v3 and v4-flash.

#### Python

```python
from sarvamai import SarvamAI

client = SarvamAI(
    api_subscription_key="YOUR_SARVAM_API_KEY"
)

# Control audio quality with sample rate
response = client.text_to_speech.convert(
    text="Hello, how are you today?",
    language_code="en-IN",
    model="bulbul:v4-flash",
    speech_sample_rate=48000  # Options: 8000, 16000, 22050, 24000, 32000, 44100, 48000. Above 24000 is REST only
)

print(response)
```

#### JavaScript

```javascript
import { SarvamAIClient } from "sarvamai";

const client = new SarvamAIClient({
  apiSubscriptionKey: 'YOUR_SARVAM_API_KEY'
});

async function main() {
  // Control audio quality with sample rate
  const response = await client.textToSpeech.convert({
    text: 'Hello, how are you today?',
    language_code: 'en-IN',
    model: 'bulbul:v4-flash',
    speech_sample_rate: 48000  // Options: 8000, 16000, 22050, 24000, 32000, 44100, 48000. Above 24000 is REST only
  });

  console.log(response);
}

main();
```

#### cURL

```bash
curl -X POST https://api.sarvam.ai/text-to-speech \
  -H "api-subscription-key: <YOUR_SARVAM_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Welcome to Sarvam AI!",
    "language_code": "en-IN",
    "model": "bulbul:v4-flash",
    "speech_sample_rate": 48000
  }'
```

> **Note**
>
> **`speech_sample_rate` values the API accepts**
>
> * **REST** (`POST /text-to-speech`): `8000`, `16000`, `22050`, `24000`, `32000`, `44100`, `48000` (all Bulbul models, including **bulbul:v3** and **bulbul:v4-flash**).
> * **Streaming** (HTTP stream and WebSocket): `8000`, `16000`, `22050`, `24000` only.
> * **Omitted:** the API returns **22050 Hz** audio.

## Limits and defaults

| Item                                                   | Value                                                                      |
| ------------------------------------------------------ | -------------------------------------------------------------------------- |
| Max characters, REST (`/text-to-speech`)               | 2,500                                                                      |
| Max characters, HTTP stream (`/text-to-speech/stream`) | 3,500                                                                      |
| Max characters, WebSocket                              | 2,500 per `text` message                                                   |
| `pace`                                                 | 0.5 to 2.0                                                                 |
| `pitch`                                                | -0.5 to 0.5                                                                |
| `loudness`                                             | 0.1 to 2.5                                                                 |
| `temperature`                                          | 0.01 to 1.0 (default 0.6)                                                  |
| `speech_sample_rate`, REST                             | 8000, 16000, 22050, 24000, 32000, 44100, 48000                             |
| `speech_sample_rate`, streaming                        | 8000, 16000, 22050, 24000                                                  |
| Default sample rate                                    | 22050 Hz                                                                   |
| `output_audio_codec` (REST)                            | `wav` (default), `mp3`, `aac`, `flac`, `linear16`, `mulaw`, `alaw`, `opus` |
| Rate limits                                            | See [Rate Limits](/api/getting-started/rate-limits)                        |

All values apply to both `bulbul:v3` and `bulbul:v4-flash`. `bulbul:v4-pro` takes up to 500 characters per request, is not available on WebSocket, and ignores `temperature`; its other values are the same. `opus` works at 8000, 16000, 24000 and 48000 Hz. At the default 22050 Hz it returns a `400`, so set `speech_sample_rate` when you use it.

## Known limitations

| Limitation                                 | Detail                                                                                                | Workaround                                                                                                          |
| ------------------------------------------ | ----------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| **No SSML support**                        | Bulbul does not support SSML tags for fine-grained prosody control                                    | Use `pace` for coarse control; split text at natural pause points. For emotion, use [Bulbul v4 Pro](#bulbul-v4-pro) |
| **Romanised Indic input degrades quality** | Transliterated input (e.g., `"Aapka order confirm ho gaya hai"`) significantly reduces output quality | Always use native script for Indic words (e.g., `"आपका order confirm हो गया है"`)                                   |
| **High sample rates are REST-only**        | `32000`, `44100` and `48000` are accepted on REST only                                                | Use 24000 Hz or lower for HTTP stream and WebSocket                                                                 |

## Next steps

#### [Developer quickstart](/api/api-guides-tutorials/text-to-speech/overview)

Make your first text-to-speech request.

#### [Voices](/api/api-guides-tutorials/text-to-speech/voices)

Browse speakers and persona voices with audio samples.

#### [API reference](/api-reference/text-to-speech/convert)

Parameters and responses for every text-to-speech endpoint.

#### [Cookbook](/api/api-guides-tutorials/text-to-speech/rest-api)

Step-by-step REST implementation guide.