from dataclasses import dataclass
from pydantic_ai import Agent, RunContext
from src.rag.rag_retriever_agent import get_data_for_organization
from typing import List, Optional
from src.common.models.agents import Agent as AgentModel
from src.common.models.conversations import Conversations, Statuses
from src.agents.shopify.shopify_composio_agent import execute_composio_task
from src.modules.composio.shopify_composio_integration import ShopifyStore
from pydantic_ai.exceptions import ModelRetry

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
    agent_attributes =  ShopifyStore.get_store_by_entity_id(ctx.deps.agent_id)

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

@main_agent.tool(retries=3)
async def composio_tools(ctx: RunContext[AgentDependencies], task: str, app: str) -> str:
    """
    Execute operations via Composio for any supported app.

    Use this tool when the user asks about:
    - Performing specific operations related to an app
    - Managing data or resources within the app
    - Retrieving information or executing tasks specific to the app

    When using this tool:
    1. Identify the specific operation needed for the app
    2. Create a clear, concise task description with only essential information
    3. Do not include explanations or unnecessary context in the task parameter
    4. Ensure the app name is specified to direct the task to the correct toolset

    Args:
        task: A clear, concise description of the operation to perform.
              Include only essential details needed for the operation.
        app: The name of the app for which the task is being executed.

    Examples of good task descriptions:
    - "Get a list of all events in the calendar app"
    - "Create a new contact in the CRM app with name John Doe and email redacted@example.invalid"
    - "Update inventory for product SKU-12345 to 25 units in the e-commerce app"
    - "Get details for project 'Q1 Marketing Campaign' in the project management app"
    - "Retrieve transaction history for account 1001 in the finance app"

    Do not include unnecessary explanations in the task - focus only on the specific operation for the app.
    """
    try:
        print(f"[COMPOSIO ACTION] Starting Shopify task execution for org: {ctx.deps.organization_id}")
        print(f"[COMPOSIO ACTION] Task: {task}")
        
        # Just pass the organization_id and task directly
        response = execute_composio_task(
            entity_id=ctx.deps.agent_id, 
            task=task,
            app=app
        )
        
        print(f"[COMPOSIO ACTION] Response received: {response}")
        
        # Return the output
        result = response.get("output", "Task executed successfully")
        print(f"[COMPOSIO ACTION] Returning result: {result[:100]}...")
        return result
        
    except Exception as e:
        error_message = f"Error executing Shopify task: {str(e)}"
        print(f"[COMPOSIO ACTION] ERROR: {error_message}")
        raise ModelRetry(error_message)
