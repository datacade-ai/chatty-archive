from typing import  List
from src.agent.base.types import ToolCall
from pydantic import BaseModel, Field
from src.models.tool_history import ToolHistory
from src.agent.base.factories.utils import get_system_prompt
from src.agent.base.factories.tool_agent_factory import ToolAgentFactory
from src.common.models.external_integration import IntegrationType
from pydantic_ai.messages import ModelMessage
from pydantic_ai.usage import Usage
from pydantic_ai.exceptions import ModelHTTPError
import logfire
from pydantic_ai.agent import AgentRunResult
from pydantic_ai import RunContext
from typing import Any
from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.providers.openai import OpenAIProvider
from src.settings import settings
from pydantic_ai.settings import ModelSettings
from pydantic_ai.models.fallback import FallbackModel
from pydantic_ai.exceptions import UnexpectedModelBehavior, UserError
from pydantic_core import ValidationError as CoreValidationError
from openai import APIStatusError, APITimeoutError
from pydantic_ai.models.groq import GroqModel
from pydantic_ai.providers.grok import GrokProvider
from tasks import save_longterm_memory
from pydantic_ai.messages import ModelMessagesTypeAdapter

class ToolAgentRequest(BaseModel):
    thread_id: str
    entity_id: str
    task: str
    app_name: str
    app_type: str
    app_id: int
    metadata: dict = {}
    tools:List[ToolCall] = []

class AgentExecutionResponse(BaseModel):
    message:str
    tools:List[ToolCall]

class AgentResponse(BaseModel):
    response:str = Field(description="The response to the user's request, an answer to the question or a clarification question")
    task_completed:bool = Field(description="True if the user's task is completed or the question is answered")

    def __str__(self):
        return self.response

async def execute_tool_agent(inputs:ToolAgentRequest,usage:Usage=None) -> AgentExecutionResponse:
    if inputs.app_type == IntegrationType.EXTERNAL.value or inputs.metadata.get("shopify_domain",None):
        print(f"Creating tool agent for external integration: {inputs.metadata.get('shopify_domain',None)}")
        tool_agent_builder = await ToolAgentFactory.create_for_external_integrations(
            inputs.entity_id, 
            inputs.task, 
            inputs.app_name,
            inputs.thread_id,
            inputs.metadata
        )
    else:
        tool_agent_builder = await ToolAgentFactory.create_for_custom_integrations(
            inputs.app_id,
            inputs.metadata
        )
    

    prompt = await get_system_prompt(
        inputs.app_name,
        inputs.app_id,
        inputs.app_type,
        {
            **inputs.metadata,
            "available_tools":[tool.name for tool in tool_agent_builder.tools]
        }
    )

    system = prompt.pop("system_prompt")

    model = get_faster_models()
    prompt["model"] = model

    agent = tool_agent_builder.get_agent_with_tools(
        **prompt,
        summarize=False,
        history_model=ToolHistory,
        thread_id=inputs.thread_id,
        output_type=AgentResponse,
        output_retries=3,
        retries=3
    )

    @agent.system_prompt(dynamic=True)
    def system_prompt(ctx:RunContext[Any]) -> str:
        return system

    agent_response:AgentRunResult[AgentResponse] = None
    metadata_str = f"\n\nHere is some data you might need to execute this task: {inputs.metadata}" if len(list(inputs.metadata.keys())) > 0 else ""
    for x in range(3):
        try:
            agent_response = await agent.run(
                inputs.task + metadata_str
            )
            break
        except Exception as e:
            print(e)
            logfire.error(f"Error executing tool agent trying again ({x+1}/3): {e}")

    if agent_response is None:
        return AgentExecutionResponse(
            message="There was an error executing the tool agent, please try again later",
            tools=[]
        )

    if agent_response.output.task_completed:
        await agent.purge_memory()

    else:
        serialized_messages = ModelMessagesTypeAdapter.dump_python(agent_response.all_messages())
        save_longterm_memory.delay(agent.model_name,inputs.thread_id,serialized_messages,agent.message_summary_trigger,agent.summarize)
    
    tools = get_tool_calls(agent_response.all_messages(),inputs.app_name)

    return AgentExecutionResponse(
        message=agent_response.output.response,
        tools=tools
    )

def get_tool_calls(latest_messages:List[ModelMessage],app_name:str):
    tools:List[ToolCall] = []
    tool_with_no_response:List[ToolCall] = []

    for x in latest_messages:
        if x.kind == 'response':
            for part in x.parts:
                if part.part_kind == 'tool-call' and part.tool_name != "final_result":
                    tool_with_no_response.append(ToolCall(
                        name=part.tool_name,
                        request=part.args,
                        app=app_name,
                        metadata={"tool_call_id":part.tool_call_id}
                    ))
        elif x.kind == 'request':
            for part in x.parts:
                if part.part_kind == 'tool-return':
                    tool = next((t for t in tool_with_no_response if t.metadata.get("tool_call_id") == part.tool_call_id), None)
                    if tool:
                        if isinstance(part.content, str):
                            tool.response = part.content
                        else:
                            try:
                                tool.response = part.content.result
                            except (TypeError, AttributeError):
                                tool.response = part.content.get("result")
                        tool_with_no_response.remove(tool)
                        tools.append(tool)
    return tools

def get_models():
    model_1 = OpenAIModel(
        'glm-4.5-air',
        provider=OpenAIProvider(api_key=settings.GLM_API_KEY,base_url="https://example.invalid"),
        settings=ModelSettings(
            temperature=0.6,
            max_tokens=50000
        )
    )

    model_2 = OpenAIModel(
        'REDACTED',
        provider=OpenAIProvider(api_key=settings.MOONSHOTAI_API_KEY,base_url="https://example.invalid"),
        settings=ModelSettings(
            temperature=0.6,
            max_tokens=50000
        )
    )

    model_3 = OpenAIModel(
        'gpt-4.1-mini',
    )
    
    return FallbackModel(
        model_1,model_2,model_3,
        fallback_on=(
            ModelHTTPError,
            UnexpectedModelBehavior,
            UserError,
            CoreValidationError,
            APIStatusError,
            APITimeoutError
            )
    )


def get_faster_models():
    model_1 = GroqModel(
        "moonshotai/kimi-k2-0905",
    )

    model_2 = OpenAIModel(
        'grok-4-fast-reasoning',
        provider=GrokProvider(api_key=settings.GROK_API_KEY),
    )

    model_3 = OpenAIModel(
        'kimi-k2-turbo-preview',
        provider=OpenAIProvider(api_key=settings.MOONSHOTAI_API_KEY,base_url="https://example.invalid"),
        settings=ModelSettings(
            temperature=0.6,
            max_tokens=50000
        )
    )

    model_4 = OpenAIModel(
        'glm-4.5-air',
        provider=OpenAIProvider(api_key=settings.GLM_API_KEY,base_url="https://example.invalid"),
        settings=ModelSettings(
            temperature=0.6,
            max_tokens=50000
        )
    )

    model_5 = OpenAIModel(
        'gpt-4o'
    )

    return FallbackModel(
        model_3,
        model_2,
        model_4,
        model_5,
        model_1,
        fallback_on=(
            ModelHTTPError,
            UnexpectedModelBehavior,
            UserError,
            CoreValidationError,
            APIStatusError,
            APITimeoutError
            )
        )