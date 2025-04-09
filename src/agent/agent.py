from dataclasses import dataclass
from pydantic_ai import Agent, RunContext
from src.rag.rag_retriever_agent import get_data_for_organization
from typing import List, Optional
from src.common.models.agents import Agent as AgentModel
from src.common.models.threads import Thread, Statuses
from src.agents.shopify.shopify_composio_agent import execute_shopify_task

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
    print(agent)
    componants = [
        agent.main_prompt if agent.main_prompt else "",
        agent.special_instructions if agent.special_instructions else "",
        agent.welcome_message if agent.welcome_message else "",
        "Identify the user's intent and use the appropriate tool.",
        "To answer questions about the knowledge base, use provided tool and ask for specific questions.",
        """
        If the user's query is related to their Shopify store (e-commerce), use the shopify_action tool for operations like product listings, order management, inventory updates, or customer information. use previous messages to construct a task if it make sense.
        """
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
    thread = Thread.find_one_by(thread_id=ctx.deps.thread_id)

    thread.status = Statuses.HUMAN
    thread.summary = summary
    thread.save()
    return f"Transferred the conversation to a human. Summary: {summary}"

@main_agent.tool
async def shopify_action(ctx: RunContext[AgentDependencies], task: str) -> str:
    """
    Execute Shopify store operations via Composio.
    
    Use this tool when the user asks about:
    - Creating or managing orders
    - Checking product information or inventory
    - Getting customer data
    - Any other Shopify store-related tasks
    
    When using this tool:
    1. Identify the specific Shopify operation needed
    2. Create a clear, concise task description with only essential information
    3. Do not include explanations or unnecessary context in the task parameter
    4. If the user asks for order details, ask for the order id if not available .
    
    Args:
        task: A clear, concise description of the Shopify operation to perform.
              Include only essential details needed for the operation.
    
    Examples of good task descriptions:
    - "Get a list of all products in the store"
    - "Create order for 2 blue t-shirts for John Smith shipping to 123 Main St, New York"
    - "Update inventory for product SKU-12345 to 25 units"
    - "Get details for product 'Summer Collection T-shirt'"
    - "Get order details for order 1001"
    
    Do not include unnecessary explanations in the task - focus only on the specific Shopify operation.
    """
    try:
        print(f"[SHOPIFY ACTION] Starting Shopify task execution for org: {ctx.deps.organization_id}")
        print(f"[SHOPIFY ACTION] Task: {task}")
        
        # Just pass the organization_id and task directly
        response = execute_shopify_task(
            entity_id=ctx.deps.agent_id, 
            task=task
        )
        
        print(f"[SHOPIFY ACTION] Response received: {response}")
        
        # Return the output
        result = response.get("output", "Task executed successfully")
        print(f"[SHOPIFY ACTION] Returning result: {result[:100]}...")
        return result
        
    except Exception as e:
        error_message = f"Error executing Shopify task: {str(e)}"
        print(f"[SHOPIFY ACTION] ERROR: {error_message}")
        return error_message
