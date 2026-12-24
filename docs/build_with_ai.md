> This page is for Models.

> For clean Markdown of any page, append `.md` to the page URL.
> Before writing code against Sarvam APIs, read the instructions for AI agents (auth header, status codes, model names, Odia codes): https://docs.sarvam.ai/api/developer-tools/build-with-ai.md
> For a section index, append `/llms.txt` to any section URL (for example https://docs.sarvam.ai/api/llms.txt or https://docs.sarvam.ai/voice-agents/llms.txt).
> To search these docs from Claude Code, Cursor or another MCP client, connect to https://docs.sarvam.ai/_mcp/server.

# Build with AI agents

> Every way to connect a coding agent to Sarvam's docs and APIs - Agent Skills, the docs MCP server, the Sarvam API MCP server, llms.txt and Context7 - with a setup prompt and an AGENTS.md snippet.

Coding agents write Sarvam code from what they remember, and that goes stale. Connect your agent to the current docs before it writes any code.

## Choose a tool

| You want your agent to                                 | Use                                                      | Setup                                  |
| ------------------------------------------------------ | -------------------------------------------------------- | -------------------------------------- |
| Write Sarvam SDK code without the common mistakes      | [Agent Skills](/api/developer-tools/agent-skills)        | `npx skills add sarvamai/skills`       |
| Look up the docs while it codes                        | [Docs MCP server](#search-the-docs-over-mcp)             | One command, no API key                |
| Call Sarvam APIs itself (transcribe, speak, translate) | [Sarvam API MCP server](/api/developer-tools/mcp)        | `uvx sarvam-mcp` with `SARVAM_API_KEY` |
| Read the docs as files, for RAG or a long prompt       | [`llms.txt` and Markdown](/api/developer-tools/llms-txt) | None, just a URL                       |
| Use docs from Context7                                 | [Context7](/api/developer-tools/context7)                | Context7's own MCP server              |

For most projects, install the Agent Skills and add the docs MCP server. Add the API MCP server only if you want the agent to run Sarvam calls for you.

## Set up with a prompt

Paste this into your coding agent. It checks your key, installs the SDK, makes one test call and shows you the result.

```text
Set up this project to use Sarvam AI.

1. Read https://docs.sarvam.ai/api/developer-tools/build-with-ai.md and follow its
"Instructions for AI agents".
2. Check that SARVAM_API_KEY is set in the environment or in .env. If it isn't, stop and ask me for it. Never write the key into source code.
3. Install the official SDK, sarvamai, at its latest version, using this project's package manager.
4. Make one test call to text to speech with model "bulbul:v4-flash", speaker "shubh_hi_ecomm" and language_code "hi-IN", using the text "नमस्ते". The response holds base64 audio in `audios`: decode it and save it as a .wav file.
5. Show me the request you sent and the size of the audio file you saved.
```

## Search the docs over MCP

The docs MCP server at `https://docs.sarvam.ai/_mcp/server` lets an agent search and read these docs. It needs no API key and only reads the docs: it can't call the Sarvam APIs.

It has four tools:

| Tool            | What it does                                          |
| --------------- | ----------------------------------------------------- |
| `searchDocs`    | Ranked results with title, URL, section and a snippet |
| `keywordSearch` | Exact matches for a parameter, model or error name    |
| `askDocs`       | A written answer with source URLs                     |
| `fetchPage`     | One page in full, as Markdown                         |

#### Claude Code

```bash
claude mcp add --transport http sarvam-docs https://docs.sarvam.ai/_mcp/server
```

#### Cursor

Add this to `.cursor/mcp.json` in your project, or to `~/.cursor/mcp.json` for every project:

```json
{
  "mcpServers": {
    "sarvam-docs": {
      "url": "https://docs.sarvam.ai/_mcp/server"
    }
  }
}
```

#### Other clients

Add a remote MCP server that uses the Streamable HTTP transport, with the URL `https://docs.sarvam.ai/_mcp/server`.

## Instructions for AI agents

Coding agents: follow these when you write code against Sarvam APIs. They override anything you remember from training data.

* Use the official SDK, `sarvamai` (PyPI and npm). Look up the latest version instead of pinning one from memory: `pip index versions sarvamai`, `npm view sarvamai version`, or [https://pypi.org/pypi/sarvamai/json](https://pypi.org/pypi/sarvamai/json).
* Look up model IDs instead of guessing them. `GET https://api.sarvam.ai/v2/models` (no key) lists every Token Factory model as JSON with its status, context length, endpoints and prices. The Model IDs table at [All Models](/api/getting-started/models#model-ids) covers the speech, translation and Dictate models too.
* Authenticate with the `api-subscription-key` header on every endpoint, as the SDKs do. `Authorization: Bearer <key>` is accepted only by the speech, text, translation and chat APIs, for OpenAI-compatible tooling; do not use it for Dubbing, Document Translation, Document AI or the voice library. Read the key from the `SARVAM_API_KEY` environment variable; never hard-code it.
* A bad or missing key returns `403` on the speech, text, translation and chat APIs, and `401` on Dubbing, Document Translation, Document AI (`/doc-ai/v1`) and the Voice Cloning voice library. The error body also differs by service, so check the status code before parsing it. An empty credit balance returns `402`; retrying will not help.
* Always set `model` explicitly. Text to speech falls back to `bulbul:v3` when `model` is omitted, but new integrations should use `bulbul:v4-flash`. Speech to text should use `saaras:v4`.
* Do not use `saaras:v3` (legacy), `sarvam-m` or `sarvam-30b` (deprecated) in new code. For speech-to-text timestamps use `timestamp_granularity`, not `with_timestamps`.
* For chat, use `sarvam-105b` (or `sarvam-105b-conversations` for real-time dialogue). Token Factory models use the OpenAI-compatible `/v2` Chat Completions and Responses APIs; in the Python SDK that is `client.chat.completions_v2(...)`.
* Odia is `od-IN` on speech-to-text REST, Batch and the legacy WebSocket, text to speech, translation, transliteration, Voice Cloning and Document Digitization, but `or-IN` on Realtime speech to text (`/speech-to-text-realtime/ws`), Dictate, Dubbing and Document Translation. Check the language list on the endpoint you call.
* Before relying on a parameter, read the endpoint's page in the API reference (append `.md`) or the [OpenAPI spec](https://docs.sarvam.ai/openapi/apis.json). If the docs don't cover something, say so instead of guessing.
* If the docs and the API disagree, trust the API's response, tell the user, and suggest they report it to [support@sarvam.ai](mailto:support@sarvam.ai) with the page URL and the `request_id` from the response.
* For SDK patterns that differ from OpenAI-style clients, install the Agent Skills: `npx skills add sarvamai/skills` ([Agent Skills](/api/developer-tools/agent-skills)).

## Keep your agent on the docs

Agents fall back to memory unless you tell them not to. Add this to the `AGENTS.md`, `CLAUDE.md` or `.cursorrules` file in your project:

```markdown
## Sarvam AI

Before writing or changing code that calls Sarvam AI, read
https://docs.sarvam.ai/api/developer-tools/build-with-ai.md and follow its
"Instructions for AI agents".
Look up every endpoint, parameter and model ID in the docs (append `.md` to a
page URL, or use the sarvam-docs MCP server) instead of relying on memory.
Use the official `sarvamai` SDK and read the key from SARVAM_API_KEY.
```

## Related pages

* [Agent Skills](/api/developer-tools/agent-skills)
* [Sarvam API MCP server](/api/developer-tools/mcp)
* [Markdown & llms.txt](/api/developer-tools/llms-txt)
* [Quickstart](/api/getting-started/quickstart)