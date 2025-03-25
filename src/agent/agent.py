from dataclasses import dataclass
from pydantic_ai import Agent, RunContext
from src.rag.rag_retriever_agent import get_data_for_organization
from typing import List
from src.common.models.agents import Agent as AgentModel

@dataclass
class AgentDependencies:
    organization_id: int
    organization_name: str
    knowledge_bases: List[str]
    agent_id: str

main_agent = Agent(
    model="openai:gpt-4o-mini",
    deps_type=AgentDependencies
)

@main_agent.system_prompt
def system_prompt(ctx:RunContext[AgentDependencies]) -> str:
    agent = AgentModel.find_one_by(id=ctx.deps.agent_id)
    print(agent)
    componants = [
        agent.main_prompt if agent.main_prompt else "",
        agent.special_instructions if agent.special_instructions else "",
        agent.welcome_message if agent.welcome_message else "",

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


