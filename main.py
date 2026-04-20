from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from searchmcp import mcp as search_mcp_server
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from auth import AuthMiddleware
from dataclasses import dataclass, field
from typing import List
import os
import uvicorn
from dotenv import load_dotenv

load_dotenv()


@dataclass
class OAuthProtectedResourceMetadata:
    authorization_servers: List[str] = field(
        default_factory=lambda: [os.getenv("AUTHORIZATION_SERVER")]
    )
    bearer_methods_supported: List[str] = field(
        default_factory=lambda: ["header"]
    )
    resource: str = field(
        default_factory=lambda: os.getenv("MCP_RESOURCE_URL")
    )
    resource_documentation: str = field(
        default_factory=lambda: os.getenv("MCP_RESOURCE_DOCS_URL")
    )
    scopes_supported: List[str] = field(
        default_factory=lambda: ["search:query"]
    )

    def __post_init__(self):
        missing = [k for k, v in self.to_dict().items() if v is None]
        if missing:
            raise ValueError(f"Missing required env vars for: {missing}")

    def to_dict(self) -> dict:
        return {
            "authorization_servers": self.authorization_servers,
            "bearer_methods_supported": self.bearer_methods_supported,
            "resource": self.resource,
            "resource_documentation": self.resource_documentation,
            "scopes_supported": self.scopes_supported,
        }


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with search_mcp_server.session_manager.run():
        yield


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.add_middleware(AuthMiddleware)

oauth_resource_metadata = OAuthProtectedResourceMetadata()


@app.get("/.well-known/oauth-protected-resource/mcp")
async def get_oauth_protected_resource():
    return JSONResponse(oauth_resource_metadata.to_dict())


app.mount("/", search_mcp_server.streamable_http_app())


if __name__ == "__main__":
    uvicorn.run(
        app,
        host=os.getenv("HOST", "localhost"),
        port=int(os.getenv("PORT", 10000)),
        log_level=os.getenv("LOG_LEVEL", "debug"),
    )