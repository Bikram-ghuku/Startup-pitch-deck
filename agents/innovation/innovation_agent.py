"""
Innovation agent that suggests product features and implementation approaches.
"""
from typing import Dict
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage
from states.agent_state import MarketResearchState
from agents.output_format import answer_format
from agents.search_loop import ask_with_search

async def generate_innovation_proposal(state: MarketResearchState) -> Dict:
    """
    Generate innovative product features and implementation approaches.
    Takes a MarketResearchState and returns state dict.
    """
    llm = ChatGroq(
        groq_api_key=state.groq_api_key,
        model_name="openai/gpt-oss-20b",
        reasoning_effort="low",
        temperature=0.7,
        max_tokens=3000  # includes reasoning tokens
    )
    
    sections = "3 sections: what the customer gets, the one or two added features, and how it is built"
    if state.current_critique:
        sections = "4 sections: what the customer gets, the one or two added features, how it is built, and what changed after the last critique"

    # Let the LLM autonomously decide when to use web search
    messages = [
        SystemMessage(content="""You are an innovation strategist. Your goal is to propose innovative 
        product features and implementation approaches based on the original product idea and market analysis. 
        Focus on practical innovation that addresses market needs while being technically feasible.
        
        You have access to a web_search tool. Use it to research technical solutions and innovations when needed."""),
        HumanMessage(content=f"""Generate an innovation proposal for this product:
        
        Product Description:
        {state.product_description}
        
        Market Analysis:
        {state.market_synthesis}

        Last Critique:
        {state.current_critique}

        Last Innovation Proposal:
        {state.current_proposal}
        
        Research technical innovations and market trends as needed. Then propose innovative features focusing on:
        1. Core product features that enhance the original idea
        2. Highly defined features that are not already in the market
        3. Features that can be added to improve its value proposition and are feasible to implement
        4. High level description of the features and how they can be implemented
        
        Keep the product recognisable: the same customer, the same basic use, at most two added features.
        Prefer simple features a small team could build. Never invent test results, customers or partners.
        Address the points from the last critique.
        {answer_format(sections)}""")
    ]
    
    state.current_proposal = await ask_with_search(llm, messages, state)
    return state.dict()
