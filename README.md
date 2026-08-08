# searchmcp

A [Model Context Protocol (MCP)](https://modelcontextprotocol.io) server that exposes a web **search** tool (backed by Tavily), wrapped in a FastAPI HTTP server and secured with OAuth 2.0 bearer-token authentication via [Scalekit](https://scalekit.com).

The server implements the **MCP OAuth 2.0 protected resource metadata** flow, so any standards-compliant MCP client can discover the authorization server and requested scopes before calling the tools.

## Demo

[Watch the demo video](https://drive.google.com/file/d/1O2fF0EOysw1TgeWMxEu6FPlJOQ9UKLUr/view)

## Features

- **MCP `search` tool** — web search via Tavily with configurable result limits.
- **MCP Streamable HTTP transport** — mounted at `/` on a FastAPI app.
- **OAuth 2.0 authentication** — bearer tokens validated against Scalekit (issuer + audience + scope checks).
- **Resource server metadata** — `/.well-known/oauth-protected-resource/mcp` endpoint per the MCP authorization spec.
- **Graceful degradation** — if Scalekit credentials are missing, auth is disabled with a warning (useful for local development).
- **CORS enabled** for cross-origin MCP clients.

## Architecture

```mermaid
flowchart LR
    subgraph Client["MCP Client / AI Assistant"]
        MC[MCP Client]
    end

    subgraph AS["Authorization Server (Scalekit)"]
        SCK[Scalekit OAuth Server]
    end

    subgraph Server["searchmcp (this repo)"]
        FA[FastAPI App<br/>port 10000]
        MD[Resource Metadata<br/>/.well-known/oauth-protected-resource/mcp]
        AM[AuthMiddleware<br/>token + scope validation]
        MCP[FastMCP Server<br/>Streamable HTTP]
        TAV[Tavily Client]
    end

    TP[Tavily Search API]

    MC -- "GET /.well-known/oauth-protected-resource/mcp" --> MD
    MC -- "1. Authorize / get token" --> SCK
    SCK -- "2. Access token (Bearer)" --> MC
    MC -- "3. MCP request + Bearer token" --> FA
    FA --> AM
    AM -- "4. Validate token (issuer/audience) + scope" --> SCK
    AM -- "valid -> pass through" --> MCP
    MCP -- "invoke search tool" --> TAV
    TAV -- "search results" --> TP
```

### Request flow

1. The MCP client fetches resource metadata to learn the authorization server and required scopes.
2. The client obtains an access token from the authorization server (Scalekit).
3. The client calls the MCP endpoint with the `Authorization: Bearer <token>` header.
4. `AuthMiddleware` validates the token against Scalekit (issuer + audience), then checks the token's `scope` against the required scope for the endpoint path.
5. On success, the request is forwarded to the FastMCP server, which invokes the `search` tool against Tavily.
6. On failure, the client receives `401` (with a `WWW-Authenticate` header) or `403` (missing scope).

## Project Structure

```
mcp-with-auth/
├── main.py          # FastAPI app: lifespan, CORS, auth middleware, resource metadata, mounts MCP app
├── auth.py          # Scalekit client + AuthMiddleware (bearer token & scope validation)
├── searchmcp.py     # FastMCP server definition with the `search` Tavily tool
├── requirements.txt # Python dependencies
├── .gitignore
└── README.md
```

## Prerequisites

- Python 3.9+ (uses `dict` union/`list[str]`-style typing in `auth.py`)
- A [Scalekit](https://scalekit.com) account and application (environment URL, client ID, client secret)
- A [Tavily](https://tavily.com) API key
- An MCP client to test with (e.g. Claude Desktop, `mcp-remote`, or the MCP inspector)

## Installation

```bash
# 1. Clone the repository
git clone <repo-url>
cd mcp-with-auth

# 2. Create a virtual environment (recommended)
python -m venv .venv
# Windows
.\.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create the .env file from the table below
cp .env.example .env   # if provided, or create one manually
```

## Environment Variables

Create a `.env` file in the project root. Required variables are marked; the server will **refuse to start** if `AUTHORIZATION_SERVER`, `MCP_RESOURCE_URL`, or `MCP_RESOURCE_DOCS_URL` are missing.

| Variable                    | Required | Default                           | Description                                                        |
| --------------------------- | -------- | --------------------------------- | ------------------------------------------------------------------ |
| `SCALEKIT_ENVIRONMENT_URL`  | Yes      | —                                 | Scalekit environment URL (also used as the token issuer)           |
| `SCALEKIT_CLIENT_ID`        | Yes      | —                                 | Scalekit OAuth client ID                                           |
| `SCALEKIT_CLIENT_SECRET`    | Yes      | —                                 | Scalekit OAuth client secret                                       |
| `MCP_RESOURCE_URL`          | Yes      | —                                 | Resource URL / expected token audience                             |
| `MCP_RESOURCE_DOCS_URL`     | Yes      | —                                 | Resource documentation URL (published in metadata)                 |
| `AUTHORIZATION_SERVER`      | Yes      | —                                 | Authorization server URL (published in metadata)                   |
| `TAVILY_API_KEY`            | Yes      | —                                 | Tavily API key for the `search` tool                               |
| `SCOPE_RULES`               | No       | `/tools/search=search:query`      | Comma-separated `path=scope` pairs mapping endpoints to scopes     |
| `WWW_AUTHENTICATE_REALM`    | No       | `mcp-server`                      | Realm name in the `WWW-Authenticate` challenge                     |
| `RESOURCE_METADATA_URL`     | No       | `http://localhost:10000/.well-known/oauth-protected-resource/mcp` | URL advertised in the `WWW-Authenticate` header |
| `HOST`                      | No       | `localhost`                       | Host to bind the server to                                         |
| `PORT`                      | No       | `10000`                           | Port to bind the server to                                         |
| `LOG_LEVEL`                 | No       | `debug`                           | Uvicorn log level                                                  |
| `TAVILY_MAX_RESULTS`        | No       | `5`                               | Default `max_results` for the search tool                          |
| `TAVILY_MAX_RESULTS_LIMIT`  | No       | `20`                              | Upper bound enforced for `max_results`                             |

> **Note:** If the three Scalekit credentials (`SCALEKIT_ENVIRONMENT_URL`, `SCALEKIT_CLIENT_ID`, `SCALEKIT_CLIENT_SECRET`) are not all set, the server starts with **authentication disabled** and prints a warning — useful for local testing.

## Running the Server

```bash
python main.py
```

or with uvicorn directly:

```bash
uvicorn main:app --host localhost --port 10000 --log-level debug
```

The server starts on `http://localhost:10000` (or the `HOST`/`PORT` you configured).

### Verify it's running

```bash
# Resource metadata (public, no auth required)
curl http://localhost:10000/.well-known/oauth-protected-resource/mcp

# MCP endpoint without a token -> 401 + WWW-Authenticate challenge
curl -i http://localhost:10000/tools/search

# MCP endpoint with a valid token
curl -i http://localhost:10000/tools/search \
  -H "Authorization: Bearer <valid_access_token>"
```

Expected responses:

- Metadata returns the authorization server, resource URL, and supported scopes.
- Unauthenticated tool calls return `401` with a `WWW-Authenticate: Bearer realm=..., resource_metadata=...` header.
- A valid token without the required scope returns `403`.
- A valid token with the required scope returns the search results.

## Connecting an MCP Client

Point your MCP client at the streamable HTTP endpoint:

```json
{
  "mcpServers": {
    "searchmcp": {
      "type": "http",
      "url": "http://localhost:10000/",
      "auth": {
        "type": "oauth2"
      }
    }
  }
}
```

Because the server advertises `/.well-known/oauth-protected-resource/mcp`, an OAuth-capable client will automatically discover the authorization server and the required `search:query` scope, then exchange tokens before invoking tools.

## How Authentication Works

1. **Resource metadata discovery** — `main.py` exposes the MCP OAuth protected-resource metadata, built from the `AUTHORIZATION_SERVER`, `MCP_RESOURCE_URL`, and `MCP_RESOURCE_DOCS_URL` env vars (`main.py:70`).
2. **Token validation** — `AuthMiddleware` (`auth.py:47`) rejects requests that lack a `Bearer` token. Tokens are validated against Scalekit with the issuer fixed to `SCALEKIT_ENVIRONMENT_URL` and the audience fixed to `MCP_RESOURCE_URL` (`auth.py:104`).
3. **Scope enforcement** — after validation, the token's `scope` claim is checked against the required scope for the request path, resolved from the `SCOPE_RULES` map (`auth.py:25`). Only `/tools/search` requires a scope by default.
4. **Error responses** — `401` responses include a `WWW-Authenticate` header pointing clients to the resource metadata URL so they can re-authenticate correctly.
5. **Public endpoints** — any path containing `.well-known` bypasses authentication (`auth.py:49`).

## Deployment Notes

- Set `HOST`/`PORT` appropriately (e.g. `0.0.0.0:10000`) and run behind a TLS-terminating reverse proxy in production.
- Keep `SCALEKIT_CLIENT_SECRET` and `TAVILY_API_KEY` out of version control (they are already in `.gitignore` via `.env`).
- `CORS` is wide open (`allow_origins=["*"]`) — restrict origins for production use.
- Deploy on any platform that supports Python + ASGI (Render, Railway, Fly.io, a container, etc.).

## Tool Reference

### `search`

```python
search(query: str, max_results: int = 5) -> dict
```

Searches the web using the Tavily API.

- `query` — the search query (must not be empty).
- `max_results` — number of results (clamped to `1..TAVILY_MAX_RESULTS_LIMIT`, default `20`).

Returns a dictionary with the search results, or an `{"error": ...}` payload if the query is invalid, the API key is missing, or the upstream call fails.
