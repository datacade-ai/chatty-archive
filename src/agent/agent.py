from dataclasses import dataclass
from pydantic_ai import Agent, RunContext
from src.rag.rag_retriever_agent import get_data_for_organization

@dataclass
class AgentDependencies:
    organization_id: int
    organization_name: str

main_agent = Agent(
    model="openai:gpt-4o-mini",
    deps_type=AgentDependencies
)

@main_agent.system_prompt
def system_prompt(ctx:RunContext[AgentDependencies]) -> str:
    return (
        "You are a helpful assistant that can help with a wide range of tasks."
        "You help users by getting data from the knowledge base."

    )

@main_agent.tool
async def get_data(ctx:RunContext[AgentDependencies], question: str) -> str:
    """
    Ask specific questions about the knowledge base.
    Always form complete, grammatically correct questions.
    The response will either provide relevant information or indicate if the data is not available.
    """
    return await get_data_for_organization(ctx.deps.organization_id, question)


