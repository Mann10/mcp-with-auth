from mcp.server.fastmcp import FastMCP
from tavily import TavilyClient
import os
from dotenv import load_dotenv

load_dotenv()

mcp = FastMCP("Search Tools")

TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")
DEFAULT_MAX_RESULTS = int(os.getenv("TAVILY_MAX_RESULTS", 5))
TAVILY_MAX_RESULTS_LIMIT = int(os.getenv("TAVILY_MAX_RESULTS_LIMIT", 20))

tavily_client = TavilyClient(api_key=TAVILY_API_KEY) if TAVILY_API_KEY else None


@mcp.tool()
def search(query: str, max_results: int = DEFAULT_MAX_RESULTS) -> dict:
    """Search the web using Tavily search engine.

    Args:
        query: The search query
        max_results: Maximum number of results to return (default: 5)

    Returns:
        A dictionary containing search results
    """
    if not tavily_client:
        return {"error": "Tavily API key not configured"}

    if not query.strip():
        return {"error": "Search query cannot be empty"}

    if not (1 <= max_results <= TAVILY_MAX_RESULTS_LIMIT):
        return {"error": f"max_results must be between 1 and {TAVILY_MAX_RESULTS_LIMIT}"}

    try:
        return tavily_client.search(query=query, max_results=max_results)
    except Exception as e:
        return {"error": str(e)}