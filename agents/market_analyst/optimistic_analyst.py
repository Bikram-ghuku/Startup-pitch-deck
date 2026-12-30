"""
Optimistic market analysis that focuses on opportunities and growth potential.
"""
from typing import Dict
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage
from states.agent_state import MarketResearchState
from agents.output_format import answer_format
from agents.search_loop import ask_with_search

async def analyze_optimistically(state: MarketResearchState) -> Dict:
    """
    Analyze a product from an optimistic market perspective.
    Takes a MarketResearchState and returns state dict.
    """
    llm = ChatGroq(
        groq_api_key=state.groq_api_key,
        model_name="openai/gpt-oss-20b",
        reasoning_effort="low",
        temperature=0.7,
        max_tokens=3000  # includes reasoning tokens
    )
    
    # Let the LLM autonomously decide when to use web search
    messages = [
        SystemMessage(content="""You are an optimistic market analyst. Your goal is to identify promising 
        market opportunities and growth potential. While staying grounded in reality, you focus on positive 
        indicators and potential for success.
        
        You have access to a web_search tool. Use it to research information when needed."""),
        HumanMessage(content=f"""Analyze the market potential for this product:
        
        Product Description: {state.product_description}
        
        Research the market opportunities, customer needs, and growth potential. Then give your analysis, choosing the points that matter most from:
        1. Market opportunities and growth indicators
        2. Target customer segments and their needs
        3. Competitive advantages
        4. Market timing and trends
        5. Potential for success
        
        While maintaining credibility, emphasize positive signals and growth potential.
        {answer_format("4 sections, the strongest reason first")}""")
    ]
    
    state.optimistic_analysis = await ask_with_search(llm, messages, state)
    return state.dict()
