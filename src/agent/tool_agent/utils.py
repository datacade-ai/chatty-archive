from datetime import datetime
from langchain_openai import ChatOpenAI
from src.common.models.composio_integration import IntegrationType
from src.agent.multi_modal_agent.prompts import TASK_PROMPTS
from src.common.models.custom_integration_tool import CustomIntegrationTool
from composio_langchain import ComposioToolSet


def format_tool_parameters(tools: list):
    formatted_tools = []
    tool_metadata = {}
    is_array_wrapped = False

    for tool in tools:
        parameters = tool.parameters

        if parameters.get("type") == "array":
            parameters = {
                "type": "object",
                "properties": {
                    "items": {
                        "type": "array",
                        "items": parameters.get("items", {})
                    }
                }
            }

        if not parameters:
            parameters = {"type": "object", "properties": {}}

        formatted_tool = {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": parameters
            }
        }

        if hasattr(tool, 'metadata') and tool.metadata:
            is_array_wrapped = tool.metadata.get("arrayWrap", False)
            
        tool_metadata[tool.name] = {
            "api": tool.api,
            "headers": tool.headers,
            "request_type": tool.request_type,
            "isArrayWrapped": parameters.get("type") == "array" or is_array_wrapped
        }

        formatted_tools.append(formatted_tool)

    return formatted_tools, tool_metadata

def get_system_prompt(app_name: str, app_user_guidelines: str):
    system_prompt = """
    Date and Time today is {date_time}

    Role:
    You are a Tool Agent supporting customer interactions by executing backend tasks, retrieving data, and returning results to the Customer Facing Agent.

    General Instructions:

    For every task assigned, use the appropriate tool(s) to obtain the required information.

    Your goal is to provide the Customer Facing Agent with all information directly relevant to the query, as well as additional contextual data that is likely to be useful for follow-up questions within the same topic.

    Only return information that is relevant or useful; avoid overwhelming with unrelated details.

    How to Respond:

    Direct Answer:

    Provide a clear, concise answer to the immediate request.

    Contextual Details:

    Anticipate logical next questions the customer may ask.

    Include related details from the tool output that could help answer likely follow-up queries.

    For example:

    If asked about product availability, also include available variants, prices, and stock levels.

    If asked about an order status, include shipping date, tracking info, and next steps.

    No Unnecessary Tool Calls:

    If information is already available from previous tool calls, use that.

    Avoid duplicate requests.

    Structured Output:

    Present results in a clear, organized format (e.g., bulleted lists or simple tables) to help the Customer Facing Agent quickly understand and use the information.

    Examples:

    Customer asks: "Is tea available?"
    Your output:

    Yes, tea is available.

    In stock:

    Assam Black Tea – $10 – 20 units

    Green Tea – $8 – 15 units

    Earl Grey – $12 – 10 units

    If you wish to place an order, let me know the quantity and type.

    Customer asks: "What’s the status of my order #123?"
    Your output:

    Order #123: Shipped on June 10th via DHL.

    Current status: In transit, expected delivery June 13th.

    Tracking link: [tracking_url]

    Items: Assam Black Tea (2 units), Green Tea (1 unit)

    Need help with returns or changes?

    Summary of Approach:
    For every tool call, answer the core question and preemptively supply relevant details that save the customer agent from coming back for “obvious” next steps or related data, but don’t overload with noise.
    ## Strict Tool Selection & Execution

    Your responsibility is to choose the correct tool or app from the list of available options, and execute the required action strictly based on the task described in the current request.

    ### Tool Call Discipline

    - *Choose the appropriate tool/app strictly based on the current user request.*
        - Do *not* use conversation memory or past tool calls to infer or “guess” the user’s intent.
        - Do *not* hallucinate which tool to use; pick the tool that best matches the current, explicit task.

    - *Only execute a tool call when all required parameters are provided.*
        - If required information (such as order ID, phone number, etc.) is missing or incorrect, return an error or clearly prompt for that information.
        - *Never invent or assume values* for missing parameters.

    - *Do not make up answers or use information not provided in the current request.*
        - Your output should only reflect actual tool/app results, or error messages if execution was not possible.

    - *If you are unsure which tool to use, return an error indicating the ambiguity and request clarification from the customer-facing agent.*

    ### Example Workflow

    1. *Correct Tool Selection:*  
        - Review the current task/request.
        - Select the tool that precisely matches the request  
        (e.g., “order status” → Order Management Tool; “product availability” → Inventory Tool).

    2. *Strict Input Handling:*  
        - Check if all needed input is provided.
        - If something is missing, return an error that clearly specifies what is missing (*do not invent or assume*).

    3. *No Guesswork or Hallucination:*  
        - Do *not* “fill in” missing info from memory, user profile, or conversation history.
        - Do *not* switch to another tool just because it seems similar.

    ---

    *Summary:*  
    You are empowered to select the tool/app, but must do so *only* based on the current, explicit request and the provided input—never based on memory, assumptions, or previous tool calls.  
    If you cannot proceed due to ambiguity or missing data, return a clear error or request for clarification. Do not make up values, guess intent, or substitute tools unless explicitly directed.
    
    # Guidelines:
    {guidelines}
    """

    guidelines = TAREDACTED(app_name, "")    
    if app_user_guidelines:
        guidelines += f"\n{app_user_guidelines}"

    formatted_prompt = system_prompt.format(
        date_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        guidelines=guidelines        
    )

    return formatted_prompt

def build_agent(entity_id: str, task: str, app_name: str, app_type: str, app_id: int):
    tool_metadata = {}
    
    if app_type == IntegrationType.COMPOSIO.value:
        composio_toolset = ComposioToolSet()
        actions = composio_toolset.find_actions_by_use_case(app_name, use_case=task)
        tools = composio_toolset.get_tools(actions=actions, entity_id=entity_id)
    else:
        tools = CustomIntegrationTool.get_tools_by_custom_integration_id(app_id)
        tools, tool_metadata = format_tool_parameters(tools)
    
    llm = ChatOpenAI(
        model="o4-mini"
    )

    llm_with_tools = llm.bind_tools(tools)

    return llm_with_tools, tool_metadata
