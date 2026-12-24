> This page is for Models.

> For clean Markdown of any page, append `.md` to the page URL.
> Before writing code against Sarvam APIs, read the instructions for AI agents (auth header, status codes, model names, Odia codes): https://docs.sarvam.ai/api/developer-tools/build-with-ai.md
> For a section index, append `/llms.txt` to any section URL (for example https://docs.sarvam.ai/api/llms.txt or https://docs.sarvam.ai/voice-agents/llms.txt).
> To search these docs from Claude Code, Cursor or another MCP client, connect to https://docs.sarvam.ai/_mcp/server.

# Models

> Complete overview of Sarvam AI's specialized models for Indian languages. Choose the right model for your use case - from speech processing to text generation, translation, and Document AI.

Every model shares one API key and one credit balance. There are two families:

* **[Sarvam models](/api/api-guides-tutorials/models)**: Sarvam's own models, trained and evaluated on Indian languages, accents, and code-mixed input. They cover speech to text, text to speech, translation, and Document AI, plus Sarvam 105B for text generation and Sarvam Prism for decisions.
* **[Open-weight models](/api/token-factory/models)**: GLM, Gemma, DeepSeek, Kimi, Qwen, Clef, and EmbeddingGemma, running on Sarvam infrastructure.

You call Sarvam 105B, Sarvam Prism, and the open-weight models through [Token Factory](/api/token-factory).

This page lists every model in both families, with language support and how to choose.

> **Tip**
>
> New to building for Indian languages? Start with [Building for Indian Languages](/api/getting-started/building-for-india), a practical guide to language coverage, code-mixing, scripts, native numerals, 8kHz telephony audio, and pronunciation control.

## Model IDs

The exact value to send as `model`, and its status. "Default" means the API uses it when you leave `model` out. Always set `model` explicitly: defaults can change.

| Model                                | `model` value                                    | API                                               | Status                       | Notes                                                                                                                                                                       |
| ------------------------------------ | ------------------------------------------------ | ------------------------------------------------- | ---------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Saaras v4                            | `saaras:v4`                                      | Speech to text (REST, Batch, Realtime, WebSocket) | Current, default             | Use for all new speech-to-text code                                                                                                                                         |
| Saaras v3                            | `saaras:v3`                                      | Speech to text                                    | Legacy                       | Removal not announced. Change only `model` to move to v4                                                                                                                    |
| Saaras v3 Realtime                   | `saaras:v3-realtime`                             | Realtime speech to text                           | Legacy                       | Removal not announced                                                                                                                                                       |
| Bulbul v4 Flash                      | `bulbul:v4-flash`                                | Text to speech                                    | Current, recommended         | 200+ persona voices                                                                                                                                                         |
| Bulbul v4 Pro                        | `bulbul:v4-pro`                                  | Text to speech (REST, HTTP stream)                | Limited access               | Expressive, with emotion and sound tags. 500 characters per request                                                                                                         |
| Bulbul v3                            | `bulbul:v3`                                      | Text to speech                                    | Current, default             | Used when `model` is left out                                                                                                                                               |
| Mayura                               | `mayura:v1`                                      | Translate                                         | Current, default             | 11 languages, all modes, `auto` source                                                                                                                                      |
| Sarvam-Translate                     | `sarvam-translate:v1`                            | Translate                                         | Current                      | 22 Indian languages and English, formal mode only                                                                                                                           |
| Sarvam Vision                        | `sarvam-vision-v1`                               | Document AI Parse and Extract                     | Current, default             | The only accepted value. `sarvam-vision` returns `400 MODEL_INVALID`                                                                                                        |
| Dictate                              | `dictate-v1-2026-11-05`, `dictate-v1-2026-11-04` | Dictate                                           | Current (dated snapshots)    | A snapshot never changes and is kept for at least 90 days after notice of retirement. See [Pin a model version](/api/api-guides-tutorials/dictate/how-to/pin-model-version) |
| Sarvam 105B                          | `sarvam-105b`                                    | Chat Completions (`/v2`, legacy `/v1`), Responses | Current                      | 128K context, reasoning on (`low` by default). For agentic and multi-step tasks                                                                                             |
| Sarvam 105B Conversations            | `sarvam-105b-conversations`                      | Chat Completions (`/v2`, legacy `/v1`), Responses | Current                      | 32K context, no reasoning. For real-time dialogue and voice agents                                                                                                          |
| Sarvam Prism                         | `sarvam-prism`                                   | Decisions (`/v2/systemone`)                       | Current                      |                                                                                                                                                                             |
| GLM-5.3                              | `glm5.3`                                         | `/v2` Chat Completions, Responses                 | Current                      | Token Factory                                                                                                                                                               |
| GLM-5.3 Flash                        | `glm5.3-flash`                                   | `/v2` Chat Completions, Responses                 | Current                      | Token Factory                                                                                                                                                               |
| Gemma 4 31B                          | `gemma4`                                         | `/v2` Chat Completions, Responses                 | Current                      | Token Factory                                                                                                                                                               |
| DeepSeek V4.1 Flash 1214             | `deepseekv4.1-flash-1214`                        | `/v2` Chat Completions, Responses                 | Current                      | Token Factory                                                                                                                                                               |
| DeepSeek V4.1 Flash 1017             | `deepseekv4.1-flash-1017`                        | `/v2` Chat Completions, Responses                 | Current                      | Token Factory                                                                                                                                                               |
| DeepSeek V4.1 Flash 1017 Interactive | `deepseekv4.1-flash-1017-interactive`            | `/v2` Chat Completions, Responses                 | Current                      | The same model on a high-throughput deployment: over 200 output tokens a second, against about 80                                                                           |
| DeepSeek V4 Pro                      | `deepseekv4-pro`                                 | `/v2` Chat Completions, Responses                 | Beta, Provisioned Throughput | Enabled per organisation                                                                                                                                                    |
| Kimi K3.1 Pro                        | `kimi-k3.1-pro`                                  | `/v2` Chat Completions, Responses                 | Beta, Provisioned Throughput | Enabled per organisation                                                                                                                                                    |
| Qwen 3.8 27B                         | `qwen38-27b`                                     | `/v2` Chat Completions, Responses                 | Current                      | Token Factory                                                                                                                                                               |
| Clef                                 | `clef`                                           | Decisions (`/v2/systemone`)                       | Current                      | Token Factory                                                                                                                                                               |
| EmbeddingGemma 2                     | `embeddinggemma-2`                               | Embeddings (`/v2/embeddings`)                     | Current                      | Token Factory                                                                                                                                                               |
| Saarika v2.5                         | `saarika:v2.5`                                   | Speech to text                                    | Deprecated                   | Use `saaras:v4` with `mode="transcribe"`                                                                                                                                    |
| Saaras v2.5                          | `saaras:v2.5`                                    | Speech to text translate                          | Deprecated                   | Use `saaras:v4` with `mode="translate"`                                                                                                                                     |
| Sarvam-M                             | `sarvam-m`                                       | Chat Completions                                  | Removed                      | The API rejects it. Use `sarvam-105b`                                                                                                                                       |
| Sarvam-30B                           | `sarvam-30b`                                     | Chat Completions                                  | Removed                      | The API rejects it. Use `sarvam-105b`                                                                                                                                       |

Document AI Split and Classify, Instant Voice Cloning and Dubbing don't take a `model` value.

> **Tip**
>
> **For code and agents:** [`GET https://api.sarvam.ai/v2/models`](/api-reference/chat/models-v2) returns every Token Factory model as JSON, with its ID, status, context length, endpoints, reasoning defaults and prices. It needs no API key.

See [Deprecations and legacy APIs](/api/getting-started/deprecations) for every deprecated endpoint and parameter.

## Model selection guide

**Sarvam Models**: trained for Indian languages:

| Model                                                                            | API                          | Description                                                                                                                                                              |
| -------------------------------------------------------------------------------- | ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| [Saaras v4](/api/api-guides-tutorials/models/saaras)                             | Speech to Text               | Latest, default ASR model — 23 language support (22 Indian + Global/Indian English) and multiple output modes: transcribe, translate, verbatim, translit, codemix.       |
| [Bulbul v4 Flash](/api/api-guides-tutorials/models/bulbul)                       | Text to Speech               | Latest text-to-speech model — 200+ persona voices with natural prosody, and the same request/response contract as v3.                                                    |
| [Bulbul v4 Pro](/api/api-guides-tutorials/text-to-speech/bulbul-v4-pro)          | Text to Speech               | Expressive text-to-speech model for stories, ads and voice-overs, directed with emotion and sound tags. Limited access.                                                  |
| [Bulbul v3](/api/api-guides-tutorials/models/bulbul)                             | Text to Speech               | Stable text-to-speech model with 30+ named speakers across 11 languages (10 Indian + English). The API default when `model` is omitted.                                  |
| [Sarvam Instant Voice Cloning](/api/api-guides-tutorials/voice-cloning/overview) | Instant Voice Cloning (Beta) | Create a voice from a short reference clip and synthesize speech with it across 12 Indian languages - clone inline per request, or save the voice once and reuse its ID. |
| [Mayura](/api/api-guides-tutorials/models/mayura)                                | Text Translation             | High-quality translation between 11 languages (10 Indian + English) with context preservation.                                                                           |
| [Sarvam-Translate](/api/api-guides-tutorials/models/sarvam-translate)            | Text Translation             | Extended translation support for all 23 languages (22 Indian + English) with superior accuracy.                                                                          |
| [Sarvam Vision](/api/api-guides-tutorials/models/sarvam-vision)                  | Document AI                  | Extract and digitize content from documents in 23 languages with accurate OCR and structured output.                                                                     |

## Token Factory

Token Factory models are available on **`/v2`** using the same Sarvam API key and credits.

> **Note**
>
> DeepSeek V4 Pro and Kimi K3.1 Pro are on **Provisioned Throughput** and are enabled per
> organisation. Every other Token Factory model, including Clef and EmbeddingGemma 2, is serverless.
> See [Provisioned Throughput](/api/token-factory/models#provisioned-throughput).

| Model                                                                                     |             Context window | Modality                                                                           |       Reasoning       |
| ----------------------------------------------------------------------------------------- | -------------------------: | ---------------------------------------------------------------------------------- | :-------------------: |
| [Sarvam 105B](/api/token-factory/models/sarvam-105b)                                      |                128K tokens | Text → text                                                                        | Yes, `low` by default |
| [Sarvam 105B Conversations](/api/token-factory/models/sarvam-105b#conversational-variant) |                 32K tokens | Text → text                                                                        |           No          |
| [Sarvam Prism](/api/token-factory/models/sarvam-prism)                                    | 32,768 tokens per question | Text → probabilities ([Decisions API](/api-reference/decisions/systemone))         |           No          |
| [GLM-5.3](/api/token-factory/models/glm-5-3)                                              |           1,048,576 tokens | Text → text                                                                        |          Yes          |
| [GLM-5.3 Flash](/api/token-factory/models/glm-5-3-flash)                                  |           1,048,576 tokens | Text + image → text                                                                |          Yes          |
| [Gemma 4 31B](/api/token-factory/models/gemma-4-31b)                                      |             262,144 tokens | Text + image → text                                                                |  Yes, off by default  |
| [DeepSeek V4.1 Flash 1017](/api/token-factory/models/deepseek-v4.1-flash-1017)            |           1,048,576 tokens | Text + image → text                                                                |          Yes          |
| [DeepSeek V4.1 Flash 1214](/api/token-factory/models/deepseek-v4.1-flash-1214)            |           1,048,576 tokens | Text + image → text                                                                |          Yes          |
| [DeepSeek V4 Pro](/api/token-factory/models/deepseek-v4-pro)                              |           1,000,000 tokens | Text → text                                                                        |          Yes          |
| [Kimi K3.1 Pro](/api/token-factory/models/kimi-k3.1-pro)                                  |           1,048,576 tokens | Text + image + video → text                                                        |          Yes          |
| [Qwen 3.8 27B](/api/token-factory/models/qwen-3-8-27b)                                    |             262,144 tokens | Text + image → text                                                                |          Yes          |
| [Clef](/api/token-factory/models/clef)                                                    |  65,536 tokens per request | Text + image → probabilities ([Decisions API](/api-reference/decisions/systemone)) |           No          |
| [EmbeddingGemma 2](/api/token-factory/models/embeddinggemma-2)                            |     8,192 tokens per input | Text → 768-dimension embedding                                                     |           No          |

[Compare the Token Factory models →](/api/token-factory/models)

Already using these models through another provider? See the migration guides for [OpenRouter](/api/token-factory/migrations/from-openrouter/overview), [Fireworks AI](/api/token-factory/migrations/from-fireworks/overview), or [Together AI](/api/token-factory/migrations/from-together/overview).

## Language support overview

Language coverage varies by model. Check the table below before picking one. Full per-model tables are linked from each model's own page.

| Model                                                                             | Languages                                                                                                                             | Status                 |
| --------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- | ---------------------- |
| **Saaras v4** (speech to text)                                                    | 23 (22 Indian + Global/Indian English), [full list](/api/api-guides-tutorials/models/saaras#language-support)                         | Recommended            |
| **Sarvam Translate** (Text Translation)                                           | 23 (22 Indian + English), [full list](/api/api-guides-tutorials/models/sarvam-translate#language-support)                             | Active                 |
| **Sarvam Vision** (Document AI)                                                   | 23 (22 Indian + English), [full list](/api/api-guides-tutorials/models/sarvam-vision#supported-languages)                             | Active                 |
| **Bulbul v4 Flash** (text to speech)                                              | 11 (10 Indian + English), plus English–Hindi code-mixed voices, [full list](/api/api-guides-tutorials/models/bulbul#language-support) | Latest                 |
| **Bulbul v4 Pro** (text to speech)                                                | 11 (10 Indian + English), [full list](/api/api-guides-tutorials/models/bulbul#language-support)                                       | Limited access         |
| **Bulbul v3** (text to speech)                                                    | 11 (10 Indian + English), [full list](/api/api-guides-tutorials/models/bulbul#language-support)                                       | Active (API default)   |
| **Sarvam Instant Voice Cloning**                                                  | 12 Indian languages, [full list](/api/api-guides-tutorials/voice-cloning/supported-languages)                                         | Active (Beta)          |
| **Mayura** (Text Translation)                                                     | 11 (10 Indian + English), [full list](/api/api-guides-tutorials/models/mayura#language-support)                                       | Active                 |
| **Sarvam-105B** (Chat LLM)                                                        | 11 (10 Indian + English), `sarvam-105b`                                                                                               | Serverless             |
| **Sarvam-105B Conversations** (Chat LLM)                                          | 11 (10 Indian + English), `sarvam-105b-conversations`                                                                                 | Serverless             |
| **GLM-5.3** (Chat LLM, [open-weight](/api/token-factory/models))                  | See the model page for language coverage                                                                                              | Serverless             |
| **GLM-5.3 Flash** (Chat LLM, [open-weight](/api/token-factory/models))            | See the model page for language coverage                                                                                              | Serverless             |
| **Gemma 4 31B** (Chat LLM, [open-weight](/api/token-factory/models))              | See the model page for language coverage                                                                                              | Serverless             |
| **DeepSeek V4.1 Flash 1017** (Chat LLM, [open-weight](/api/token-factory/models)) | See the model page for language coverage                                                                                              | Serverless             |
| **DeepSeek V4.1 Flash 1214** (Chat LLM, [open-weight](/api/token-factory/models)) | See the model page for language coverage                                                                                              | Serverless             |
| **DeepSeek V4 Pro** (Chat LLM, [open-weight](/api/token-factory/models))          | See the model page for language coverage                                                                                              | Provisioned Throughput |
| **Kimi K3.1 Pro** (Chat LLM, [open-weight](/api/token-factory/models))            | See the model page for language coverage                                                                                              | Provisioned Throughput |
| **Qwen 3.8 27B** (Chat LLM, [open-weight](/api/token-factory/models))             | Not published; test with your languages                                                                                               | Serverless             |
| **Clef** (Decision model, [open-weight](/api/token-factory/models))               | Not published; test with your languages                                                                                               | Serverless             |
| **EmbeddingGemma 2** (Text embeddings, [open-weight](/api/token-factory/models))  | Not published; test with your languages                                                                                               | Serverless             |

### 23-language set (Saaras v4, Sarvam Translate, Sarvam Vision)

| Language  | Code    |   | Language | Code     |
| --------- | ------- | - | -------- | -------- |
| Hindi     | `hi-IN` |   | Assamese | `as-IN`  |
| Bengali   | `bn-IN` |   | Urdu     | `ur-IN`  |
| Kannada   | `kn-IN` |   | Nepali   | `ne-IN`  |
| Malayalam | `ml-IN` |   | Konkani  | `kok-IN` |
| Marathi   | `mr-IN` |   | Kashmiri | `ks-IN`  |
| Odia      | `od-IN` |   | Sindhi   | `sd-IN`  |
| Punjabi   | `pa-IN` |   | Sanskrit | `sa-IN`  |
| Tamil     | `ta-IN` |   | Santali  | `sat-IN` |
| Telugu    | `te-IN` |   | Manipuri | `mni-IN` |
| English   | `en-IN` |   | Bodo     | `brx-IN` |
| Gujarati  | `gu-IN` |   | Maithili | `mai-IN` |
|           |         |   | Dogri    | `doi-IN` |

### 11-language set (Bulbul v4 Flash, Mayura, Sarvam-105B)

| Language | Code    |   | Language  | Code    |
| -------- | ------- | - | --------- | ------- |
| Hindi    | `hi-IN` |   | Kannada   | `kn-IN` |
| Bengali  | `bn-IN` |   | Malayalam | `ml-IN` |
| Tamil    | `ta-IN` |   | Marathi   | `mr-IN` |
| Telugu   | `te-IN` |   | Punjabi   | `pa-IN` |
| Gujarati | `gu-IN` |   | Odia      | `od-IN` |
| English  | `en-IN` |   |           |         |

---

## Use cases

#### Voice assistant

### Build a multilingual voice assistant

1. **Speech Input**: Use Saaras v4 with `mode="transcribe"` to convert user speech to text
2. **Understanding**: Process with Sarvam-105B for intelligent responses
3. **Speech Output**: Convert responses to speech with Bulbul

Perfect for customer service, smart home devices, and accessibility applications.

[Learn how to build a voice agent with LiveKit →](/api/integration/build-voice-agent-with-live-kit)

#### Content localization

### Localize content across Indian languages

Build end-to-end multilingual experiences from audio to translated speech:

1. **Transcribe speech**: Use Saaras v4 with `mode="transcribe"` to accurately convert audio in Indian languages into text.
2. **Translate at scale**: Convert transcripts across 23 languages (22 Indian + English) with Sarvam Translate.
3. **Generate localized audio**: Turn translated text into natural, production-ready speech with Bulbul's high-quality voices.

This gives you a complete pipeline, speech → text → translation → localized audio, enabling developers to deliver fully localized content for apps, videos, learning platforms, and product experiences with minimal engineering effort.

#### Call center analytics

### Analyze multilingual customer interactions

1. **Speech Recognition**: Convert calls to text with Saaras v4 (`mode="transcribe"`)
2. **Translation**: Use Saaras v4 with `mode="translate"` for English output
3. **Insights**: Extract patterns and sentiment from conversations

Essential for customer experience optimization and compliance monitoring.

[Learn how to analyze calls with our analytics cookbook →](/api/cookbook/guides/call-analytics-pipeline)

#### Educational platform

### Create inclusive learning experiences

1. **Content Translation**: Make materials accessible in 23 languages (22 Indian + English)
2. **Audio Learning**: Generate pronunciation guides with Bulbul
3. **Interactive Chat**: Enable Q\&A with Sarvam-105B in native languages

Perfect for online education, language learning, and skill development platforms.

#### Document processing

### Extract and digitize document content

1. **Document Upload**: Submit PDFs or images of documents in Indian languages
2. **Text Extraction**: Use Sarvam Vision for accurate OCR across 23 languages
3. **Structured Output**: Get clean HTML, Markdown, or JSON output with tables preserved

Ideal for digitizing government forms, invoices, legal documents, and historical records in Indian languages.

[Learn more about Document AI →](/doc-ai/getting-started/overview)

#### Legacy models

The following models are still available but are being phased out. We recommend migrating to the newer models listed above.

#### [Sarvam-M: Chat & Reasoning (Deprecated)](/api/getting-started/models/sarvam-m)

24B parameter multilingual chat model with hybrid reasoning. Deprecated and no longer available through the API. Migrate to Sarvam-105B.

#### [Sarvam-30B: Chat LLM (Deprecated)](/api/getting-started/models/sarvam-30b)

30B parameter multilingual chat model with strong reasoning and conversational capabilities. Deprecated. Migrate to Sarvam-105B.