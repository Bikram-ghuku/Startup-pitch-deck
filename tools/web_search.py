"""
Web search tool using the ddgs package.
"""
from ddgs import DDGS
from langchain_core.tools import tool


def search(query: str) -> list[dict[str, str]]:
    """Return up to 5 results with title, url and text. A failed search returns none."""
    print(f"Searching for: {query}")
    try:
        results = DDGS().text(query, max_results=5)
    except Exception as e:
        print(f"Search failed: {e}")
        return []
    return [{"title": r["title"], "url": r["href"], "text": r["body"]} for r in results]


def format_results(results: list[dict[str, str]]) -> str:
    return "\n\n".join(f"{r['title']}\n{r['url']}\n{r['text']}" for r in results) or "The search found nothing."


@tool
def web_search(query: str) -> str:
    """
    Search the web and return formatted results.

    Args:
        query: Search query string

    Returns:
        Title, URL and snippet for each result
    """
    return format_results(search(query))
