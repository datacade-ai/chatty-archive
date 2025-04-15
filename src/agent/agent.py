from dataclasses import dataclass
from pydantic_ai import Agent, RunContext
from src.rag.rag_retriever_agent import get_data_for_organization
from typing import List, Optional
from src.common.models.agents import Agent as AgentModel
from src.common.models.conversations import Conversations, Statuses
from src.common.models.composio_integration import ComposioIntegration

@dataclass
class AgentDependencies:
    organization_id: int
    organization_name: str
    knowledge_bases: List[str]
    agent_id: str
    thread_id: Optional[str] = None


main_agent = Agent(
    model="openai:gpt-4o-mini",
    deps_type=AgentDependencies
)

@main_agent.system_prompt
def system_prompt(ctx:RunContext[AgentDependencies]) -> str:
    agent = AgentModel.find_one_by(id=ctx.deps.agent_id)
    agent_attributes =  ComposioIntegration.get_store_by_entity_id(ctx.deps.agent_id)

    componants = [
        agent.main_prompt if agent.main_prompt else "",
        agent.special_instructions if agent.special_instructions else "",
        agent.welcome_message if agent.welcome_message else "",
        "Identify the user's intent and use the appropriate tool.",
        "To answer questions about the knowledge base, use provided tool and ask for specific questions.",
        "The Agent has access to the following tools: " + ", ".join(agent_attributes.apps) + " Form a specific task based on the user's query and use the composio tools to execute the task."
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
