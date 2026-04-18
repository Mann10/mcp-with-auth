from scalekit import ScalekitClient
from scalekit.common.scalekit import TokenValidationOptions
from starlette.middleware.base import BaseHTTPMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import HTTPException
from dotenv import load_dotenv
import os

load_dotenv()

# Scalekit credentials
SCALEKIT_ENV_URL = os.getenv("SCALEKIT_ENVIRONMENT_URL")
SCALEKIT_CLIENT_ID = os.getenv("SCALEKIT_CLIENT_ID")
SCALEKIT_CLIENT_SECRET = os.getenv("SCALEKIT_CLIENT_SECRET")

# Token validation config
MCP_RESOURCE_URL = os.getenv("MCP_RESOURCE_URL")
WWW_AUTHENTICATE_REALM = os.getenv("WWW_AUTHENTICATE_REALM", "mcp-server")
RESOURCE_METADATA_URL = os.getenv(
    "RESOURCE_METADATA_URL",
    "http://localhost:10000/.well-known/oauth-protected-resource/mcp"
)

# Scope rules — map endpoint paths to required scopes
SCOPE_RULES = {
    k: v
    for k, v in (
        pair.split("=")
        for pair in os.getenv("SCOPE_RULES", "/tools/search=search:query").split(",")
    )
}

WWW_AUTHENTICATE = (
    f'Bearer '
    f'realm="{WWW_AUTHENTICATE_REALM}", '
    f'resource_metadata="{RESOURCE_METADATA_URL}"'
)

# Initialize Scalekit client
if all([SCALEKIT_ENV_URL, SCALEKIT_CLIENT_ID, SCALEKIT_CLIENT_SECRET]):
    scalekit_client = ScalekitClient(SCALEKIT_ENV_URL, SCALEKIT_CLIENT_ID, SCALEKIT_CLIENT_SECRET)
else:
    scalekit_client = None
    print("WARNING: Scalekit environment variables not set. Authentication is disabled.")


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if ".well-known" in request.url.path:
            return await call_next(request)

        if scalekit_client is None:
            return await call_next(request)

        try:
            auth_header = request.headers.get("Authorization")
            if not auth_header or not auth_header.startswith("Bearer "):
                raise HTTPException(status_code=401, detail="Missing or invalid authorization header")

            token = auth_header.split(" ")[1]

            claims = validate_token_and_get_claims(token)
            if not claims:
                raise HTTPException(status_code=401, detail="Invalid token")

            token_scopes = claims.get("scope", "").split()

            required_scope = SCOPE_RULES.get(request.url.path)
            if required_scope and required_scope not in token_scopes:
                raise HTTPException(status_code=403, detail=f"Missing required scope: {required_scope}")

            return await call_next(request)

        except HTTPException as e:
            if e.status_code == 401:
                return JSONResponse(
                    status_code=401,
                    content={"error": e.detail},
                    headers={"WWW-Authenticate": WWW_AUTHENTICATE},
                )
            return JSONResponse(
                status_code=403,
                content={"error": e.detail},
            )


def validate_token_with_issuer_audience(token: str) -> bool:
    if scalekit_client is None:
        print("WARNING: Scalekit client not initialized. Token validation disabled.")
        return True

    options = TokenValidationOptions(
        issuer=SCALEKIT_ENV_URL,
        audience=[MCP_RESOURCE_URL],
    )

    try:
        return scalekit_client.validate_access_token(token, options=options)
    except Exception as ex:
        print(f"Token validation failed: {ex}")
        return False


def validate_token_and_get_claims(token: str) -> dict:
    if scalekit_client is None:
        print("WARNING: Scalekit client not initialized. Token validation disabled.")
        return {}

    options = TokenValidationOptions(
        issuer=SCALEKIT_ENV_URL,
        audience=[MCP_RESOURCE_URL],
    )

    return scalekit_client.validate_token(token, options=options)