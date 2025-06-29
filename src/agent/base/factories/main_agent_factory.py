from src.agent.base.base_agent import Agent
from src.settings import settings
from src.common.models.agents import Agent as AgentModel
from typing import Callable,Optional,Any
from pydantic_ai import RunContext, Tool
from src.agent.base.prompts import MAIN_PROMPT
from datetime import datetime
from src.agent.base.types import ToolCall
import aiohttp
from src.common.models.conversations import Conversations
from variables import NEXT_API_KEY, NEXT_PUBLIC_URL
from pydantic_ai.messages import ModelMessagesTypeAdapter
from src.agent.base.impl.tool_agent_impl import ToolAgentRequest, execute_tool_agent
from src.rag.boto.bedrock_agent_runtime import BedrockAgentRuntimeManager
from mypy_boto3_bedrock_agent_runtime.type_defs import KnowledgeBaseRetrievalResultTypeDef
from typing import List
from src.agent.utils import get_response_from_chunks

class MainAgentFactory:
    def __init__(
            self,
            agent:AgentModel,
            deps_type:type = None,
            thread_id:str = None,
            **base_agent_kwargs
            ) -> None:
        tools = []

        if agent.knowledge_base_enabled:
            tools.append(self.get_knowledge_base_tool(agent))
        
        if agent.transfer_to_human_enabled:
            tools.append(self.get_transfer_to_human_tool(thread_id))
        
        if agent.tool_calling_assistant_enabled:
            tools.append(self.get_tool_calling_assistant(thread_id,agent.id))
        
        tools.append(self.get_resolve_conversation_tool(thread_id))
        self.agent = Agent(
            model=settings.MAIN_MODEL,
            thread_id=thread_id,
            deps_type=deps_type,
            tools=tools,
            **base_agent_kwargs
        )
        self.agent_model = agent

        @self.agent.system_prompt(dynamic=True)
        def system_prompt(ctx:RunContext[Any]) -> str:
            deps_dict = ctx.deps.__dict__ if hasattr(ctx.deps, '__dict__') else ctx.deps
            return MAIN_PROMPT.format(
                **deps_dict,
                main_prompt=agent.main_prompt if agent.main_prompt else "",
                current_date_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S %Z"),
            )            
        
    @classmethod
    def create_from_agent_id(
            cls,
            agent_id:str,
            thread_id:str = None,
            deps_type:type = None,
            **base_agent_kwargs
            ):
        
        agent:Optional[AgentModel] = AgentModel.get_by_id(id = agent_id)
        
        if not agent:
            raise ValueError(f"Agent with id {agent_id} not found")
        
        return cls(
            agent=agent,
            deps_type=deps_type,
            thread_id=thread_id,
            **base_agent_kwargs
            )
    
    @staticmethod
    def get_system_prompt_runnable(agent:AgentModel) -> Callable[[RunContext],str]:
        def system_prompt(ctx:RunContext[Any]) -> str:
            deps_dict = ctx.deps.__dict__ if hasattr(ctx.deps, '__dict__') else ctx.deps
            return MAIN_PROMPT.format(
                deps_dict,
                main_prompt=agent.main_prompt if agent.main_prompt else "",
                current_date_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S %Z"),
            )
        return system_prompt

    @staticmethod
    def get_knowledge_base_tool(agent:AgentModel) -> Tool:
        async def tool_func(ctx:RunContext[Any],question:str) -> str:
            retriever = BedrockAgentRuntimeManager(agent_id=ctx.deps.agent_id)
            answer : List[KnowledgeBaseRetrievalResultTypeDef] = retriever.retrieve(question)
            
            if len(answer) == 0:
                return "No results found"

            chunks = []
            sources = set()
            
            for a in answer:
                chunks.append(a["content"]["text"])
                sources.add(a["location"]["s3Location"]["uri"])

            response = await get_response_from_chunks(chunks,question)
            
            ctx.deps.sources = list(sources)
            ctx.deps.tools_used.append(ToolCall(name="knowledge_base", response=response,request=question))
            
            return response
        
        return Tool(
            name="knowledge_base",
            description="""Ask specific questions about the knowledge base.
            Always form complete, grammatically correct questions.
            The response will either provide relevant information or indicate if the data is not available.""",
            function=tool_func
        )
    
    @staticmethod
    def get_transfer_to_human_tool(conversation_id:str) -> Tool:
        async def tool_func(ctx:RunContext[Any]) -> str:
            conversation = Conversations.find_one_by(id=conversation_id)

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
            
            ctx.deps.tools_used.append(ToolCall(name="transfer_to_human"))
            return "Conversation transferred to a human"
        
        return Tool(
            name="transfer_to_human",
            description="""Transfer the conversation to a human. If you are unable to handle it or the user askes you to transfer the conversation to a human.""",
            function=tool_func
        )
    
    @staticmethod
    def get_tool_calling_assistant(thread_id:str,agent_id:str) -> Tool:
        async def tool_func(ctx:RunContext[Any],prompt:str,app:str,app_type:str,app_id:int,metadata:dict={}) -> str:
                deps = ToolAgentRequest(
                    entity_id=agent_id,
                    task=prompt,
                    app_name=app,
                    app_type=app_type,
                    app_id=app_id,
                    thread_id=thread_id,
                    metadata={**ctx.deps.metadata, **metadata}
                )

                result = await execute_tool_agent(deps,ctx.usage)
                output = ModelMessagesTypeAdapter.validate_python(result.messages)[-1]
                
                ctx.deps.tools_used.extend(x for x in result.tools)
                
                return "\n".join([x.content for x in output.parts])
        
        return Tool(
            name="tool_calling_assistant",
            description="""Use this tool to guide you on how to sucessfully perform the task.""",
            function=tool_func
        )
    
    @staticmethod
    def get_resolve_conversation_tool(conversation_id:str) -> Tool:
        async def tool_func(ctx:RunContext[Any]) -> str:
            conversation = Conversations.find_one_by(id=conversation_id)
    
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
                    print(response.status)
                    print(response_data)

            ctx.deps.tools_used.append(ToolCall(name="resolve_conversation", metadata={}))
            return "Conversation resolved"
        
        return Tool(
            name="resolve_conversation",
            description="""If the user's issue is resolved get a confirmation from them and resolve the conversation.
            You must resolve the conversations this is one of your main KPIs.""",
            function=tool_func
        )

