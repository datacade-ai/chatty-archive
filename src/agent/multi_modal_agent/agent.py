from dataclasses import dataclass,field
from pydantic_ai import Agent, RunContext
from src.rag.retriever import Retriever
from typing import List, Optional
from src.common.models.agents import Agent as AgentModel
from src.agent.multi_modal_agent.prompts import MAIN_PROMPT
from datetime import datetime
from src.agent.tool_agent.agent import AgentDependencies as ComposioAgentDependencies, graph as composio_graph
from pydantic import BaseModel, Field
from pydantic_ai.messages import ModelMessagesTypeAdapter
import time
import aiohttp
from variables import NEXT_PUBLIC_URL, NEXT_API_KEY
from src.common.models.conversations import Conversations


class Action(BaseModel):
    name: str
    app_type: str
    app_id:int = None
    description: Optional[str] = None
    user_guidelines: Optional[str] = None

class ToolCall(BaseModel):
    name: str
    metadata: dict = Field(default_factory=dict)

@dataclass
class AgentDependencies:
    agent_id: str
    past_conversation_summary: Optional[str] = None
    memory_context: Optional[str] = None
    available_actions: Optional[List[Action]] = None
    thread_id: Optional[str] = None
    sources:List = None
    agent: AgentModel = None
    metadata: dict = field(default_factory=dict)
    tools_used: List[ToolCall] = field(default_factory=list)

main_agent = Agent(
    model="openai:gpt-4.1",
    deps_type=AgentDependencies
)

@main_agent.system_prompt(dynamic=True)
def system_prompt(ctx:RunContext[AgentDependencies]) -> str:
    agent = ctx.deps.agent
    system_prompt = MAIN_PROMPT.format(
        current_date_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S %Z"),
        main_prompt=agent.main_prompt if agent.main_prompt else "",
        available_actions=ctx.deps.available_actions if ctx.deps.available_actions else "No available actions found",
        memory_context=ctx.deps.memory_context if ctx.deps.memory_context else "No relevant memories found",
        past_conversation_summary=ctx.deps.past_conversation_summary if ctx.deps.past_conversation_summary else "No past conversation summary found",
    )
    return system_prompt

@main_agent.tool
async def get_data(ctx:RunContext[AgentDependencies], question: str) -> str:
    """
    Ask specific questions about the knowledge base.
    Always form complete, grammatically correct questions.
    The response will either provide relevant information or indicate if the data is not available.
    """
    start_time = time.time()
    retriever = Retriever()
    answer = await retriever.ask(question,ctx.deps.agent_id)
    ctx.deps.sources = answer.source_nodes
    ctx.deps.tools_used.append(ToolCall(name="get_data", metadata={"question": question, "answer": answer.response}))
    print(f"get_data took {time.time() - start_time:.2f} seconds")
    return answer.response

@main_agent.tool
async def transfer_to_human(ctx:RunContext[AgentDependencies],summary:str) -> str:
    """
    Transfer the conversation to a human. If you are unable to handle it or the user askes you to transfer the conversation to a human.
    Args:
        summary: A summary of the conversation. explaining why the user reached out and what the issue is.
    """
    conversation = Conversations.find_one_by(thread_id=ctx.deps.thread_id)

    print(f"transferring conversation to human {conversation.id}")
    
    async with aiohttp.ClientSession() as session:
        async with session.post(
            url=f"{NEXT_PUBLIC_URL}/api/conversation/internal/human-handoff",
            json={
                "conversationId": conversation.id
            },
            headers={
                "api-key": NEXT_API_KEY
            }
        ) as response:
            response_data = await response.json()
            print(response_data)
    
    ctx.deps.tools_used.append(ToolCall(name="transfer_to_human", metadata={}))
    return "Conversation transferred to a human"

@main_agent.tool
async def tool_calling_assistant(ctx:RunContext[AgentDependencies],prompt:str, app:str,app_type:str,app_id:int,metadata:dict={}):
    """
    This is your tool assistant. You can give it a task and an app it will guide you on how to sucessfully perform the task.
    Args:
        prompt: The prompt you are passing to the tool calling assistant.
        app: The app to perform the task on.
        app_type: The type of app to perform the task on either "composio" or "custom"
        app_id: The id of the app to perform the task on.
        metadata: The metadata for the app. The tool assistant will inform you what you need to pass here if required.
    """
    start_time = time.time()
    deps = ComposioAgentDependencies(
        entity_id=ctx.deps.agent_id,
        task=prompt,
        app_name=app,
        app_type=app_type,
        app_id=app_id,
        thread_id=ctx.deps.thread_id,
        metadata={**ctx.deps.metadata, **metadata}
    )

    result = await composio_graph.ainvoke(deps)
    output = ModelMessagesTypeAdapter.validate_python(result.get("messages"))[-1]
    print(f"tool_calling_assistant took {time.time() - start_time:.2f} seconds")
    ctx.deps.tools_used.append(ToolCall(name="tool_calling_assistant", metadata={"task": prompt, "app": app, "app_type": app_type, "app_id": app_id, "misc":metadata}))
    return "\n".join([x.content for x in output.parts])

@main_agent.tool
async def resolve_conversation(ctx:RunContext[AgentDependencies]) -> str:
    """
    If the user's issue is resolved get a confirmation from them and resolve the conversation.
    You must resolve the conversations this is one of your main KPIs.
    """

    conversation = Conversations.find_one_by(thread_id=ctx.deps.thread_id)
    
    async with aiohttp.ClientSession() as session:
        async with session.post(
            url=f"{NEXT_PUBLIC_URL}/api/conversation/internal/close-conversation",
            json={
                "conversationId": conversation.id,
                "isClosed": True
            },
            headers={
                "api-key": NEXT_API_KEY
            }
        ) as response:
            response_data = await response.json()
            print(response_data)

    ctx.deps.tools_used.append(ToolCall(name="resolve_conversation", metadata={}))
    return "Conversation resolved"

