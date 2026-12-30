"""
Web search tool using the ddgs package.
"""
from ddgs import DDGS
from langchain_core.tools import tool


@tool
def web_search(query: str) -> str:
    """
    Search the web and return formatted results.
    
    Args:
        query: Search query string
        
    Returns:
        Title, URL and snippet for each result
    """
    try:
        print(f"Searching for: {query} \n\n")
        results = DDGS().text(query, max_results=5)
        return "\n\n".join(f"{r['title']}\n{r['href']}\n{r['body']}" for r in results)
    except Exception as e:
        print(f"Error in web_search: {str(e)}")
        return f"Search failed for '{query}'. Error: {str(e)}"
