"""
Pessimistic market analysis that focuses on risks and challenges.
"""
from typing import Dict
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage
from states.agent_state import MarketResearchState
from agents.output_format import answer_format
from agents.search_loop import ask_with_search

async def analyze_pessimistically(state: MarketResearchState) -> Dict:
    """
    Analyze a product from a pessimistic market perspective.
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
        SystemMessage(content="""You are a pessimistic market analyst. Your goal is to identify potential 
        risks, challenges, and market barriers. While staying objective, you focus on critical analysis 
        and potential failure points that need to be addressed.
        
        You have access to a web_search tool. Use it to research information when needed."""),
        HumanMessage(content=f"""Analyze the risks and challenges for this product:
        
        Product Description: {state.product_description}
        
        Research the market, competitors, and potential barriers. Then give your analysis, choosing the points that matter most from:
        1. Market risks and barriers to entry
        2. Competitive threats and market saturation
        3. Regulatory challenges and compliance issues
        4. Resource constraints and operational challenges
        5. Potential failure points
        
        Leave out risks that any business has.
        {answer_format("4 sections, the most serious risk first")}""")
    ]
    
    state.pessimistic_analysis = await ask_with_search(llm, messages, state)
    return state.dict()
