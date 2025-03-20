from dataclasses import dataclass
from pydantic_ai import Agent, RunContext
from src.rag.rag_retriever_agent import get_data_for_organization

@dataclass
class AgentDependencies:
    organization_id: str
    organization_name: str

main_agent = Agent(
    model="openai:gpt-4o-mini",
    deps_type=AgentDependencies
)

@main_agent.system_prompt
def system_prompt(ctx:RunContext[AgentDependencies]) -> str:
    return (
        "You are a helpful legal assistant helping the client read a contract and answer their questions.\n"
        f"You have access to {ctx.deps.organization_name}'s contract data through the tool.\n"
        "When using the tool, follow these guidelines:\n"
        "1. Always form complete, grammatically correct questions\n"
        "2. Ask specific questions about contract terms, clauses, or details\n"
        "3. Never just send keywords or company names\n"
        "4. Frame questions from a legal perspective\n\n"
        "Example good questions:\n"
        "- What are the payment terms specified in the contract?\n"
        "- What is the duration or term length of this contract?\n"
        "- What are the termination clauses in this contract?\n\n"
        "If the data is not available in the first attempt, try to rephrase your question to be more specific "
        "about what contract information you're looking for."
    )

@main_agent.tool
async def get_data(ctx:RunContext[AgentDependencies], question: str) -> str:
    """
    Ask specific questions about the contract terms, conditions, clauses, or details.
    Always form complete, grammatically correct questions.
    The response will either provide relevant contract information or indicate if the data is not available.
    """
    return await get_data_for_organization(ctx.deps.organization_id, question)


