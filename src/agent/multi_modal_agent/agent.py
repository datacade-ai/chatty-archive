from dataclasses import dataclass,field
from pydantic_ai import Agent, RunContext
from src.rag.retriever import Retriever
from typing import List, Optional
from src.common.models.agents import Agent as AgentModel
from src.common.models.conversations import Conversations, Statuses
from src.agent.multi_modal_agent.prompts import MAIN_PROMPT
from datetime import datetime
from src.agent.tool_agent.agent import AgentDependencies as ComposioAgentDependencies, graph as composio_graph
from pydantic import BaseModel
from pydantic_ai.messages import ModelMessagesTypeAdapter
import time
from src.agent.utils import summarize_and_save_thread
import aiohttp
from variables import NEXT_PUBLIC_URL

class Action(BaseModel):
    name: str
    app_type: str
    app_id:int = None
    description: Optional[str] = None
    user_guidelines: Optional[str] = None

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
    print(f"get_data took {time.time() - start_time:.2f} seconds")
    return answer.response

@main_agent.tool
async def transfer_to_human(ctx:RunContext[AgentDependencies],summary:str) -> str:
    """
    Transfer the conversation to a human. If you are unable to handle it or the user askes you to transfer the conversation to a human.
    Args:
        summary: A summary of the conversation. explaining why the user reached out and what the issue is.
    """
    start_time = time.time()
    thread = Conversations.find_one_by(thread_id=ctx.deps.thread_id)
    
    if not thread:
        print(f"transfer_to_human took {time.time() - start_time:.2f} seconds")
        return 

    thread.status = Statuses.HUMAN
    thread.summary = summary
    thread.save()
    result = f"Transferred the conversation to a human. Summary: {summary}"
    print(f"transfer_to_human took {time.time() - start_time:.2f} seconds")
    return result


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
    print("output->",[x.content for x in output.parts])
    return "\n".join([x.content for x in output.parts])

@main_agent.tool
async def resolve_conversation(ctx:RunContext[AgentDependencies]) -> str:
    """
    If the user's issue is resolved get a confirmation from them and resolve the conversation.
    If the user is not satisfied with you performance you must transfer the conversation to a human.
    """

    thread = Conversations.find_one_by(thread_id=ctx.deps.thread_id)
    
    if not thread:
        return
    
    await summarize_and_save_thread(ctx.deps.thread_id)

    async with aiohttp.ClientSession() as session:
        async with session.post(
            url=f"{NEXT_PUBLIC_URL}/api/conversation/human-handoff",
            json={
                "conversation_id": thread.id
            }
        ) as response:
            response_data = await response.json()
            print(response_data)
    
    return "Conversation resolved"

