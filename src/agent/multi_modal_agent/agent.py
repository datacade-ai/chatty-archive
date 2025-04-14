from dataclasses import dataclass
from pydantic_ai import Agent, RunContext
from src.rag.rag_retriever_agent import get_data_for_organization
from typing import List, Optional
from src.common.models.agents import Agent as AgentModel
from src.common.models.conversations import Conversations, Statuses

@dataclass
class AgentDependencies:
    knowledge_bases: List[str]
    agent_id: str
    thread_id: Optional[str] = None

    past_conversation_summary: Optional[str] = None
    memory_context: Optional[str] = None


main_agent = Agent(
    model="openai:gpt-4o-mini",
    deps_type=AgentDependencies
)

@main_agent.system_prompt(dynamic=True)
def system_prompt(ctx:RunContext[AgentDependencies]) -> str:
    agent = AgentModel.find_one_by(id=ctx.deps.agent_id)
    
    componants = [
        agent.main_prompt if agent.main_prompt else "",
        agent.special_instructions if agent.special_instructions else "",
        agent.welcome_message if agent.welcome_message else "",
        f"Relavant memories: {ctx.deps.memory_context}" if ctx.deps.memory_context else "No relevant memories found",
        f"This conversation already has messaged a summary of the conversation: {ctx.deps.past_conversation_summary}" if ctx.deps.past_conversation_summary else "No past conversation summary found",
        "To answer questions about the knowledge base, use provided tool and ask for specific questions.",
    ]
    return "\n".join(componants)

@main_agent.tool
async def get_data(ctx:RunContext[AgentDependencies], question: str) -> str:
    """
    Ask specific questions about the knowledge base.
    Always form complete, grammatically correct questions.
    The response will either provide relevant information or indicate if the data is not available.
    """
    return await get_data_for_organization(ctx.deps.knowledge_bases, question)

@main_agent.tool
async def transfer_to_human(ctx:RunContext[AgentDependencies],summary:str) -> str:
    """
    Transfer the conversation to a human. If you are unable to handle it or the user askes you to transfer the conversation to a human.
    Args:
        summary: A summary of the conversation. explaining why the user reached out and what the issue is.
    """
    thread = Conversations.find_one_by(thread_id=ctx.deps.thread_id)
    
    if not thread:
        return 

    thread.status = Statuses.HUMAN
    thread.summary = summary
    thread.save()
    return f"Transferred the conversation to a human. Summary: {summary}"

