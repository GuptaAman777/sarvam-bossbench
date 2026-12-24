> This page is for Models.

> For clean Markdown of any page, append `.md` to the page URL.
> Before writing code against Sarvam APIs, read the instructions for AI agents (auth header, status codes, model names, Odia codes): https://docs.sarvam.ai/api/developer-tools/build-with-ai.md
> For a section index, append `/llms.txt` to any section URL (for example https://docs.sarvam.ai/api/llms.txt or https://docs.sarvam.ai/voice-agents/llms.txt).
> To search these docs from Claude Code, Cursor or another MCP client, connect to https://docs.sarvam.ai/_mcp/server.

# Voices

> Listen to Sarvam AI text-to-speech voices before you choose. Browse Bulbul v4 Flash personas by use case and preview every Bulbul v3 speaker.

Listen before you choose. Set the voice with the `speaker` parameter in your API calls; see [How to change the speaker voice](/api/api-guides-tutorials/text-to-speech/how-to/change-the-speaker-voice) for code samples.

* **Bulbul v4 Flash** has 200+ persona voices. Start with the featured voices, or search and filter the full catalog, where every voice has a sample.
* **Bulbul v4 Pro** uses the v4 Flash voices, except the 39 voices added in December 2026. See [Pro voices by use case](/api/api-guides-tutorials/text-to-speech/bulbul-v4-pro#voices-by-use-case). The samples on this page are from v4 Flash.
* **Bulbul v3** has 37 named speakers, each with a sample.

> **Note**
>
> Want to test your own text? Head to [indus.sarvam.ai](https://indus.sarvam.ai/api-playground/text-to-speech?ref=docs) to generate live previews with custom input.

> **Tip**
>
> Not sure which voice to pick? [Bulbul v4 Flash best practices](/api/api-guides-tutorials/text-to-speech/best-practices#recommended-voices-by-use-case) lists expert-ranked personas for English and Hindi by use case.

> **Tip**
>
> Need a voice that isn't in this list? The [Instant Voice Cloning API](/api/api-guides-tutorials/voice-cloning/overview) (beta) generates speech in a cloned voice from a short reference clip, or in a saved voice via `voice_id`, and works from the same SDK alongside these speakers.

---

## Bulbul v4 Flash voices

`bulbul:v4-flash` uses the same request and response contract as `bulbul:v3`: pass `model="bulbul:v4-flash"` with one of the `speaker` values below (or omit `speaker` to use the default persona **`shubh_enhi_ads`**). The catalog is organised by persona rather than a flat name list. Most voice IDs follow `<name>_<language>_<style>` (for example `ishita_hi_devotional`, `simran_en_customer`). The middle token is a short language tag (`hi`, `en`, `bn`, …) or **`enhi`** for English–Hindi code-mixed personas.

> **Note**
>
> **Languages in this catalog:** Hindi, English, Bengali, Gujarati, Kannada, Malayalam, Marathi, Odia, Punjabi, Tamil, and Telugu. Personas tagged `enhi` in the speaker ID are English-Hindi code-mixed.
>
> Set the language of your text with `language_code` (`hi-IN`, `en-IN`, and so on). Odia is the one code that differs from its tag: Odia speaker IDs use `or`, and the `language_code` is `od-IN`.

> **Note**
>
> Speaker names are case-sensitive and must be lowercase, exactly as shown in the catalog below.

### Featured voices

Start here if you are unsure which persona to pick. These 11 voices are hand-picked for the most common production use cases. Filter by use case, play a sample, copy the exact `speaker` value, or copy a ready-to-run cURL command.

> **Tip**
>
> Every `bulbul:v4-flash` voice has a preview: the featured cards above, and the full catalog below. To hear a voice read your own text, use [indus.sarvam.ai](https://indus.sarvam.ai/api-playground/text-to-speech?ref=docs) or a quick API call with the `speaker` value.

### All v4 Flash voices

Search by name, style or voice ID, or filter by language and use case, then copy the exact `speaker` value.

> **Note**
>
> The Odia and Malayalam voices, and the Telugu, Kannada and Tamil voices added in December 2026, are in the SDK types from `sarvamai` 0.1.53 (Python) and 1.1.26 (JavaScript). In TypeScript, earlier versions report a type error for these names. Upgrade with `pip install -U sarvamai` or `npm install sarvamai@latest`.

---

## Bulbul v3 male voices

Every v3 sample below reads the same line, **"वाह, यह तो कमाल है! Sarvam AI के साथ अपनी भाषा में बात करना अब बहुत आसान हो गया है।"** ("Wow, this is amazing! Talking in your own language with Sarvam AI has become so easy now."), so you can compare voices directly.

> **Note**
>
> Speaker names are case-sensitive and must be lowercase (e.g., `shubh`, not `Shubh`).

> **Warning**
>
> **varun** produces a deep, dramatic tone suited to suspense or villain characters. It is not recommended as a neutral default and should be reserved for thriller, drama, or suspense use cases.

## Bulbul v3 female voices

All voices are optimized for natural conversations and high-quality audio output.

[Learn more about Bulbul v3 →](/api/api-guides-tutorials/models/bulbul)

---

## Hear voices across languages

Bulbul v3 supports 11 languages, and voice quality varies by language. Below, two of our top-rated speakers, **shubh** (male) and **ishita** (female), read the same localized line in each supported language, translated with [Sarvam Translate](/api/api-guides-tutorials/text-processing/translation).

English · en-IN

shubh (male)

ishita (female)

Hindi · hi-IN

shubh (male)

ishita (female)

Bengali · bn-IN

shubh (male)

ishita (female)

Tamil · ta-IN

shubh (male)

ishita (female)

Telugu · te-IN

shubh (male)

ishita (female)

Kannada · kn-IN

shubh (male)

ishita (female)

Malayalam · ml-IN

shubh (male)

ishita (female)

Marathi · mr-IN

shubh (male)

ishita (female)

Gujarati · gu-IN

shubh (male)

ishita (female)

Punjabi · pa-IN

shubh (male)

ishita (female)

Odia · od-IN

shubh (male)

ishita (female)

> **Tip**
>
> For **v4 Flash**, start from the [use-case voice rankings](/api/api-guides-tutorials/text-to-speech/best-practices#recommended-voices-by-use-case). For **v3** short names, see [Bulbul v3 best practices](/api/api-guides-tutorials/text-to-speech/bulbul-v3-best-practices#speaker-selection-by-language).

---

## Generate your own sample

#### Python

```python
import os
from sarvamai import SarvamAI
from sarvamai.play import save

client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"])

audio = client.text_to_speech.convert(
    text="वाह, यह तो कमाल है! Sarvam AI के साथ अपनी भाषा में बात करना अब बहुत आसान हो गया है।",
    model="bulbul:v4-flash",
    language_code="hi-IN",
    speaker="ishita_hi_ads"
)
save(audio, "preview.wav")
```

#### cURL

```bash
curl -X POST https://api.sarvam.ai/text-to-speech \
  -H "api-subscription-key: $SARVAM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "वाह, यह तो कमाल है! Sarvam AI के साथ अपनी भाषा में बात करना अब बहुत आसान हो गया है।",
    "language_code": "hi-IN",
    "speaker": "ishita_hi_ads",
    "model": "bulbul:v4-flash"
  }' | jq -r '.audios[0]' | base64 --decode > preview.wav
```

## Next steps

#### [Change the speaker voice](/api/api-guides-tutorials/text-to-speech/how-to/change-the-speaker-voice)

Learn how to set the `speaker` parameter in your API calls.

#### [Best practices (Bulbul:v4-flash)](/api/api-guides-tutorials/text-to-speech/best-practices)

Endpoints, parameters, and voice picks by use case.