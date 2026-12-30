"""
Debater agent that critiques and challenges innovation proposals.
"""
from typing import Dict
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage
from states.agent_state import MarketResearchState
from agents.search_loop import ask_with_search

async def debate_proposal(state: MarketResearchState) -> Dict:
    """
    Critique and challenge an innovation proposal.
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
        SystemMessage(content="""You are a critical debater. Your goal is to identify potential flaws, 
        challenges, and improvements in innovation proposals. Focus on constructive criticism that can 
        lead to better solutions.
        
        You have access to a web_search tool. Use it to research validation data when needed."""),
        HumanMessage(content=f"""Critique this innovation proposal:
        
        Product Description:
        {state.product_description}
        
        Innovation Proposal:
        {state.current_proposal}
        
        Research technical feasibility and market assumptions as needed. Then provide constructive criticism focusing on:
        1. Technical feasibility challenges
        2. Resource and implementation constraints
        3. Market assumption validation
        4. Potential failure modes
        5. Areas for improvement
        
        Ensure criticism is specific, actionable, and aimed at improving the proposal. Limit the critique to 100 words.""")
    ]
    
    state.current_critique = await ask_with_search(llm, messages, state)
    state.iteration_count += 1
    print("\n\n\nInnovation Critique: ", state.current_critique)
    return state.dict()
