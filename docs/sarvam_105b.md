> This page is for Models.

> For clean Markdown of any page, append `.md` to the page URL.
> Before writing code against Sarvam APIs, read the instructions for AI agents (auth header, status codes, model names, Odia codes): https://docs.sarvam.ai/api/developer-tools/build-with-ai.md
> For a section index, append `/llms.txt` to any section URL (for example https://docs.sarvam.ai/api/llms.txt or https://docs.sarvam.ai/voice-agents/llms.txt).
> To search these docs from Claude Code, Cursor or another MCP client, connect to https://docs.sarvam.ai/_mcp/server.

# Sarvam-105B

> Sarvam-105B - 105B parameter flagship multilingual language model delivering state-of-the-art performance on Indian language understanding, reasoning, and generation tasks.

> **Updated weights: Sarvam-105B-1711**
>
> `sarvam-105b` now runs on the **Sarvam-105B-1711** weights.
>
> * **What changed:** the model weights behind the model.
> * **What stays the same:** model IDs, endpoints, request and response format. **No code changes needed.**
>
> Applies to both `sarvam-105b` and [`sarvam-105b-conversations`](#conversational-variant).

**Sarvam-105B (Flagship Chat LLM)**

Sarvam AI's flagship Mixture-of-Experts reasoning model trained from scratch, with Multi-head Latent Attention (MLA) for efficient long-context inference. Matches or outperforms most open and closed-source frontier models of its class across knowledge, reasoning, and agentic benchmarks.

**Highlights:**

* **105B+ total parameters**: our most capable MoE model with Multi-head Latent Attention
* Pre-trained on **12 trillion tokens** across code, math, multilingual, and web data
* **98.6 on Math500**, **88.3 on AIME 25** (96.7 with tools), **49.5 on BrowseComp**
* State-of-the-art Indian language performance: wins 90% of pairwise comparisons
* Powers **Indus**, Sarvam's AI assistant for complex reasoning and agentic workflows
* OpenAI-compatible chat completions API | Apache 2.0 open-source

## At a glance

|                       |                                                                                                                                                                                                                                                                                                             |
| --------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Weights**           | **Sarvam-105B-1711** (current), used by both model IDs                                                                                                                                                                                                                                                      |
| **Model ID**          | `sarvam-105b` (flagship) · [`sarvam-105b-conversations`](#conversational-variant) (conversational)                                                                                                                                                                                                          |
| **What it does**      | Flagship chat LLM, complex reasoning, coding, and agentic workflows (105B+ MoE with MLA). The conversational variant is post-trained for real-time dialogue and voice-agent use cases.                                                                                                                      |
| **Languages**         | 10 most-spoken Indian languages + English; native script, romanized, and code-mixed input                                                                                                                                                                                                                   |
| **APIs**              | [Chat Completions](/api/token-factory/chat-completions) (`POST /v2/chat/completions`, OpenAI-compatible, streaming supported; also on the legacy `POST /v1/chat/completions`) and the [Responses API](/api/token-factory/responses-api) (`POST /v2/responses`). Both model IDs are served on every endpoint |
| **Input limits**      | 128K-token context window (`sarvam-105b`); 32K-token context window (`sarvam-105b-conversations`), [all limits](#limits)                                                                                                                                                                                    |
| **Benchmarks**        | [Key Features](#key-features) and the [model blog](https://www.sarvam.ai/blogs/sarvam-30b-105b)                                                                                                                                                                                                             |
| **Pricing**           | ₹10 input · ₹0.25 cached input · ₹25 output per 1M tokens, <mark>introductory pricing</mark> through the end of 2026 ([Pricing page](/api/getting-started/pricing))                                                                                                                                         |
| **Best for**          | Multi-step reasoning, code generation, long-context document analysis, agentic tool use                                                                                                                                                                                                                     |
| **Known limitations** | [See below](#known-limitations)                                                                                                                                                                                                                                                                             |

## Key features

#### Flagship Indian language support

Wins 90% of pairwise comparisons across Indian language benchmarks and 84% on STEM, math, and coding. Trained extensively on native script, romanized, and code-mixed inputs across the 10 most-spoken Indian languages.

#### Advanced reasoning

98.6 on Math500, 88.3 on AIME 25 (96.7 with tools), 85.8 on HMMT, and 69.1 on Beyond AIME, reflecting deep multi-step reasoning and complex mathematical problem solving.

#### Agentic capabilities

49.5 on BrowseComp and 68.3 on Tau2 (avg.), highest among compared models. Optimized for tool use, long-horizon reasoning, and environment interaction in real-world workflows.

#### Efficient MoE architecture

Mixture-of-Experts Transformer with 128 sparse experts and Multi-head Latent Attention (MLA), a compressed attention formulation that reduces memory requirements for long-context inference.

## Learn more

For detailed information on architecture, training methodology, performance benchmarks, and inference optimizations, visit [our blog](https://www.sarvam.ai/blogs/sarvam-30b-105b).

## Model specifications

#### Key considerations

* Model IDs: `sarvam-105b`, `sarvam-105b-conversations`
* Total Parameters: 105B+ with MoE architecture and 128 sparse experts
* Attention: Multi-head Latent Attention (MLA)
* Pre-training Data: 12T tokens
* Temperature range: 0 to 2
* Top-p range: 0 to 1
* Supports streaming and non-streaming responses
* OpenAI-compatible chat completions format
* License: Apache 2.0

> **Note**
>
> **Sarvam-105B** is our flagship chat model, delivering the highest quality outputs for complex reasoning and agentic tasks. Use model ID **`sarvam-105b-conversations`** when you need a conversational variant tuned for real-time dialogue and voice agents. See [Conversational variant](#conversational-variant). **Sarvam-M (24B)** has been [deprecated](/api/getting-started/models/sarvam-m) and is no longer available through the API.

## Conversational variant

> **Info**
>
> `sarvam-105b-conversations` also runs on the **Sarvam-105B-1711** weights. No API changes.

Model ID **`sarvam-105b-conversations`** is a post-trained variant of Sarvam-105B for
**real-time conversational workloads**: voice agents, chatbots, and multi-turn dialogue
where natural, colloquial Indic responses matter more than deep reasoning traces.

|                           | `sarvam-105b`                                                                                | `sarvam-105b-conversations`                                                                                             |
| ------------------------- | -------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| **Weights**               | Sarvam-105B-1711                                                                             | Sarvam-105B-1711                                                                                                        |
| **Best for**              | Complex reasoning, coding, long-context analysis, agentic tool use                           | Real-time dialogue, voice agents, customer-facing chat                                                                  |
| **Endpoint**              | `POST /v2/chat/completions`, `POST /v2/responses`, or the legacy `POST /v1/chat/completions` | `POST /v2/chat/completions`, `POST /v2/responses`, or the legacy `POST /v1/chat/completions`                            |
| **Context window**        | 128K tokens                                                                                  | 32K tokens                                                                                                              |
| **Reasoning**             | On by default; turn it off with `reasoning_effort=None`                                      | Always off; a `reasoning_effort` level is accepted but ignored                                                          |
| **Default `temperature`** | 1.0 with reasoning on, 0.6 with reasoning off                                                | 0.6 on Chat Completions (0.5 on `/v2/responses`)                                                                        |
| **Pricing**               | [Sarvam 105B](/api/getting-started/pricing)                                                  | [Sarvam 105B Chat](/api/getting-started/pricing), same rates. <mark>Introductory pricing</mark> through the end of 2026 |

Both model IDs share the same OpenAI-compatible request schema and Indian language
coverage, but `sarvam-105b-conversations` has a smaller 32K context window (vs. 128K for
`sarvam-105b`), and it runs with reasoning off only. It doesn't support thinking mode:
if you send a `reasoning_effort` level, the request succeeds but the model doesn't reason,
so you can leave the field out. Pass the model ID in the `model` field;
the rest of the request stays the same.

The examples below call `POST /v2/chat/completions`. `/v1/chat/completions` still serves
this model, but it is legacy: use V2 for new integrations. V2 also accepts
`Authorization: Bearer <key>`, so the OpenAI SDK works with `base_url="https://api.sarvam.ai/v2"`.

#### Python

```python
from sarvamai import SarvamAI

client = SarvamAI(api_subscription_key="YOUR_SARVAM_API_KEY")

response = client.chat.completions_v2(
    model="sarvam-105b-conversations",
    messages=[
        {"role": "user", "content": "who are you?"}
    ],
    temperature=0.6,
    top_p=1,
    max_tokens=100,
)

print(response.choices[0].message.content)
```

#### JavaScript

```javascript
import { SarvamAIClient } from "sarvamai";

const client = new SarvamAIClient({
    apiSubscriptionKey: "YOUR_SARVAM_API_KEY",
});

async function main() {
    const response = await client.chat.completionsV2({
        model: "sarvam-105b-conversations",
        messages: [
            { role: "user", content: "who are you?" },
        ],
        temperature: 0.6,
        top_p: 1,
        max_tokens: 100,
    });

    console.log(response.choices[0].message.content);
}

main();
```

#### cURL

```bash
curl -X POST https://api.sarvam.ai/v2/chat/completions \
  -H "api-subscription-key: $SARVAM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "sarvam-105b-conversations",
    "messages": [
      {"role": "user", "content": "who are you?"}
    ],
    "temperature": 0.6,
    "top_p": 1,
    "max_tokens": 100
  }'
```

## Key capabilities

#### Basic chat completion

Simple, one-turn interaction where the user asks a question and the model replies with the highest quality response leveraging its 105B parameter knowledge.

#### Python

```python
from sarvamai import SarvamAI

client = SarvamAI(
    api_subscription_key="YOUR_SARVAM_API_KEY",
)

response = client.chat.completions(
    model="sarvam-105b",
    messages=[
        {"role": "user", "content": "Explain the economic impact of GST implementation in India in about 200 words."}
    ],
    temperature=0.5,
    top_p=1,
    max_tokens=6000,
)

print(response.choices[0].message.content)
```

#### JavaScript

```javascript
import { SarvamAIClient } from "sarvamai";

const client = new SarvamAIClient({
    apiSubscriptionKey: "YOUR_SARVAM_API_KEY",
});

async function main() {
    const response = await client.chat.completions({
        model: "sarvam-105b",
        messages: [
            {
                role: "user",
                content: "Explain the economic impact of GST implementation in India in about 200 words.",
            },
        ],
        temperature: 0.5,
        top_p: 1,
        max_tokens: 6000,
    });

    console.log(response.choices[0].message.content);
}

main();
```

#### cURL

```bash
curl -X POST https://api.sarvam.ai/v1/chat/completions \
  -H "api-subscription-key: $SARVAM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "messages": [
      {"role": "user", "content": "Explain the economic impact of GST implementation in India in about 200 words."}
    ],
    "model": "sarvam-105b",
    "temperature": 0.5,
    "top_p": 1,           
    "max_tokens": 6000
  }'
```

#### Multi-turn conversation

Involves multiple exchanges between the system, user, and assistant. Sarvam-105B excels at maintaining deep context across long conversations.

#### Python

```python
from sarvamai import SarvamAI

client = SarvamAI(
    api_subscription_key="YOUR_SARVAM_API_KEY",
)

response = client.chat.completions(
    model="sarvam-105b",
    messages=[
        {"role": "system", "content": "You are a senior legal advisor specializing in Indian corporate law."},
        {"role": "user", "content": "What are the key compliance requirements for a startup in India?"},
        {"role": "assistant", "content": "Key compliance requirements include company registration under the Companies Act 2013, GST registration, PF/ESI registration for employees, and annual filings with MCA."},
        {"role": "user", "content": "Can you briefly list the annual filing requirements and their deadlines?"}
    ],
    temperature=0.3,
    top_p=1,
    max_tokens=6000
)

print(response.choices[0].message.content)
```

#### JavaScript

```javascript
import { SarvamAIClient } from "sarvamai";

const client = new SarvamAIClient({
    apiSubscriptionKey: "YOUR_SARVAM_API_KEY"
});

async function main() {
    const response = await client.chat.completions({
        model: "sarvam-105b",
        messages: [
            { role: "system", content: "You are a senior legal advisor specializing in Indian corporate law." },
            { role: "user", content: "What are the key compliance requirements for a startup in India?" },
            { role: "assistant", content: "Key compliance requirements include company registration under the Companies Act 2013, GST registration, PF/ESI registration for employees, and annual filings with MCA." },
            { role: "user", content: "Can you briefly list the annual filing requirements and their deadlines?" }
        ],
        temperature: 0.3,
        top_p: 1,
        max_tokens: 6000
    });
    
    console.log(response.choices[0].message.content);
}

main();
```

#### cURL

```bash
curl -X POST https://api.sarvam.ai/v1/chat/completions \
  -H "api-subscription-key: $SARVAM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "messages": [
      {"role": "system", "content": "You are a senior legal advisor specializing in Indian corporate law."},
      {"role": "user", "content": "What are the key compliance requirements for a startup in India?"},
      {"role": "assistant", "content": "Key compliance requirements include company registration under the Companies Act 2013, GST registration, PF/ESI registration for employees, and annual filings with MCA."},
      {"role": "user", "content": "Can you briefly list the annual filing requirements and their deadlines?"}
    ],
    "model": "sarvam-105b",
    "temperature": 0.3,
    "top_p": 1,           
    "max_tokens": 6000
  }'
```

#### Streaming

Stream responses token-by-token for real-time output. Ideal for chat interfaces and applications requiring progressive response rendering.

#### Python

```python
from sarvamai import SarvamAI

client = SarvamAI(
    api_subscription_key="YOUR_SARVAM_API_KEY",
)

for chunk in client.chat.completions(
    model="sarvam-105b",
    messages=[
        {"role": "user", "content": "Write a detailed analysis of India's digital transformation journey."}
    ],
    temperature=0.7,
    max_tokens=6000,
    stream=True,
):
    if chunk.choices:
        delta = chunk.choices[0].delta
        if delta.content:
            print(delta.content, end="", flush=True)

print()
```

#### JavaScript

```javascript
import { SarvamAIClient } from "sarvamai";

const client = new SarvamAIClient({
    apiSubscriptionKey: "YOUR_SARVAM_API_KEY"
});

async function main() {
    const stream = await client.chat.completions({
        model: "sarvam-105b",
        messages: [
            { role: "user", content: "Write a detailed analysis of India's digital transformation journey." }
        ],
        temperature: 0.7,
        max_tokens: 6000,
        stream: true,
    });

    for await (const chunk of stream) {
        if (chunk.choices?.[0]?.delta?.content) {
            process.stdout.write(chunk.choices[0].delta.content);
        }
    }
    console.log();
}

main();
```

#### cURL

```bash
curl -X POST https://api.sarvam.ai/v1/chat/completions \
  -H "api-subscription-key: $SARVAM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "messages": [
      {"role": "user", "content": "Write a detailed analysis of India'\''s digital transformation journey."}
    ],
    "model": "sarvam-105b",
    "temperature": 0.7,
    "max_tokens": 6000,
    "stream": true
  }'
```

## Limits

| Limit                                    | Value                                                                                                                                                                                                                                                        |
| ---------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Context window                           | 128K tokens (`sarvam-105b`) / 32K tokens (`sarvam-105b-conversations`)                                                                                                                                                                                       |
| `max_tokens`                             | Starter 4096 / Pro 16384 / Business 128000. When omitted on `/v1/chat/completions`, it defaults to 2,048, and reasoning counts toward it. On `/v2/chat/completions`, omitting it allows generation to continue until the context limit, so set it explicitly |
| `temperature`                            | 0–2. `sarvam-105b`: default 1.0 with reasoning on (the default), 0.6 with reasoning off. `sarvam-105b-conversations`: default 0.6 on Chat Completions, 0.5 on `/v2/responses` (reasoning is always off)                                                      |
| `top_p`                                  | 0–1                                                                                                                                                                                                                                                          |
| `n` (completions per request)            | `1` only; higher values return `400`                                                                                                                                                                                                                         |
| `frequency_penalty` / `presence_penalty` | -2 to 2                                                                                                                                                                                                                                                      |
| `stop`                                   | Up to 4 sequences                                                                                                                                                                                                                                            |
| Rate limits                              | See [Rate Limits](/api/getting-started/rate-limits)                                                                                                                                                                                                          |

## Known limitations

| Limitation                         | Detail                                                                                                                                                                                                 | Workaround                                                                                                    |
| ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------- |
| **Thinking mode is on by default** | On `sarvam-105b`, reasoning (`reasoning_effort`, default `low`) is enabled by default, and reasoning tokens count toward completion tokens, a small `max_tokens` can be consumed entirely by reasoning | Increase `max_tokens` to leave room for the visible answer, or disable reasoning with `reasoning_effort=None` |

## Next steps

#### [Developer quickstart](/api/token-factory/chat-completions)

Learn how to integrate chat completion into your application.

#### [API reference](/api-reference/chat/chat-completions-v1)

Complete API documentation for chat completion endpoints.