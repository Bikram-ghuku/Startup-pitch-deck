"""
Shared by every agent that can search the web.
"""
from groq import BadRequestError
from langchain_groq import ChatGroq
from langgraph.config import get_stream_writer

from states.agent_state import MarketResearchState
from tools.web_search import format_results, search, web_search

MAX_SEARCH_ROUNDS = 3


async def ask_with_search(llm: ChatGroq, messages: list, state: MarketResearchState) -> str:
    """Let the model search a few times, then return its answer. Results are kept in state.sources."""
    # Groq returns a 400 when the model writes a malformed tool call; asking again usually works
    llm_with_tools = llm.bind_tools([web_search]).with_retry(
        retry_if_exception_type=(BadRequestError,), stop_after_attempt=4
    )
    response = await llm_with_tools.ainvoke(messages)
    for round_number in range(1, MAX_SEARCH_ROUNDS + 2):
        if not response.tool_calls:
            break
        messages.append(response)
        for tool_call in response.tool_calls:
            if round_number > MAX_SEARCH_ROUNDS:
                content = "No more searches are allowed. Answer now with what you have."
            else:
                query = tool_call["args"].get("query", "")
                get_stream_writer()({"looking_up": query})
                results = search(query)
                known = {source["url"] for source in state.sources}
                state.sources += [r for r in results if r["url"] not in known]
                content = format_results(results)
            messages.append({"role": "tool", "content": content, "tool_call_id": tool_call["id"]})
        response = await llm_with_tools.ainvoke(messages)
    if not response.content:
        raise RuntimeError("The model returned no answer")
    return response.content
