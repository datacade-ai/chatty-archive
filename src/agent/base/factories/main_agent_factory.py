from src.agent.base.base_agent import Agent
from src.common.models.agents import Agent as AgentModel
from typing import Optional,Any
from pydantic_ai import RunContext, Tool
from datetime import datetime
from src.agent.base.prompts import tool_doc_string
from src.agent.base.types import ToolCall
import aiohttp
from src.common.models.conversations import Conversations
from src.settings import settings
from src.agent.base.impl.tool_agent_impl import ToolAgentRequest, execute_tool_agent
from typing import List
from jinja2 import Template
from pydantic_ai.models.gemini import GeminiModel
from pydantic_ai.providers.google_vertex import GoogleVertexProvider
from pydantic_ai.models.fallback import FallbackModel
from pydantic_ai.exceptions import ModelHTTPError, UnexpectedModelBehavior, UserError
from pydantic_core import ValidationError as CoreValidationError
from pydantic_ai.exceptions import ModelRetry
from pydantic_ai.models.groq import GroqModel
import re
from src.agent.base.prompts import clean_response_prompt
from src.agent.base.types import TableView
from src.agent.base.types import Action
from src.agent.base.prompts import get_kwargs_async
from src.rag.gcp.gcp_data_source import DiscoveryService
from src.agent.utils import get_response_from_chunks
from pydantic_ai.messages import ModelRequest, SystemPromptPart
from src.agent.base.prompts import LAST_RAG_PROMPT

def get_fallback_model(audio_enabled:bool):
    if audio_enabled:
        model_1 = GeminiModel(
            model_name="gemini-2.5-flash-preview-latest",
        )

        provider = GoogleVertexProvider()
        model_2 = GeminiModel(
            model_name="gemini-2.5-flash",
            provider=provider
        )

    else:
        model_1 = GroqModel(
            model_name="qwen/qwen3-32b",
        )

        model_2 = GroqModel(
            model_name="openai/gpt-oss-120b",
        )

    return FallbackModel(
        model_1,model_2,
        fallback_on=(ModelHTTPError,UnexpectedModelBehavior,UserError,CoreValidationError)
    )

class MainAgentFactory:
    def __init__(
            self,
            agent:AgentModel,
            prompt_kwargs:dict,
            deps_type:type = None,
            thread_id:str = None,
            language:dict=None,
            **base_agent_kwargs,
            ) -> None:
        tools = []

        if agent.is_knowledge_base_enabled:
            tools.append(self.get_knowledge_base_tool(agent))
        
        if agent.human_handoff:
            tools.append(self.get_transfer_to_human_tool(thread_id))
        
        if agent.tool_calling_assistant_enabled:
            tools.append(self.get_tool_calling_assistant(thread_id,agent.id))
        
        if agent.table_view_enabled and base_agent_kwargs.pop("is_structured_output",False):
            tools.append(self.get_render_table_tool())
        
        system_prompt_template = prompt_kwargs.get("system_prompt")

        model = prompt_kwargs.get("model")

        tools.append(self.get_resolve_conversation_tool(thread_id))
        
        if model.startswith("google"):
            provider = GoogleVertexProvider()
            model = GeminiModel(
                model_name=model.split(":")[1],
                provider=provider
            )
        
        fallback_model = get_fallback_model(agent.audio_enabled)
        
        respond = language.get("respond",[])
        understand = language.get("understand",[])

        base_agent_kwargs["instructions"] = f"""
## LANGUAGE CONSTRAINT (NON-NEGOTIABLE)
You must *respond only in {respond}*. 
You may *understand* {understand}, but regardless of input language, 
your *entire response* (including confirmations, explanations, and examples) 
must be written exclusively in {respond}.

If the user writes in any other language, you will still respond in {respond}, 
without apologizing, translating, or mixing languages.  
Never include any text outside {respond}.

If you ever start generating text in another language, immediately stop and restart your reply entirely in {respond}.
"""
        self.agent = Agent(
            model=fallback_model,
            thread_id=thread_id,
            deps_type=deps_type,
            tools=tools,
            **base_agent_kwargs,
            end_strategy="exhaustive"
        )
        self.agent_model = agent


        @self.agent.system_prompt(dynamic=True)
        def system_prompt(ctx:RunContext[Any]) -> str:
            deps_dict = ctx.deps.__dict__ if hasattr(ctx.deps, '__dict__') else ctx.deps
            template = Template(system_prompt_template,trim_blocks=True,lstrip_blocks=True)
            return template.render(
                available_actions=deps_dict.get("available_actions",[]),
                metadata=deps_dict.get("metadata",{}),
                main_prompt=agent.main_prompt if agent.main_prompt else "",
                current_date_time=datetime.now().strftime("%Y-%m-%d %H:%M"),
            )

        @self.agent.output_validator
        async def output_validator(ctx:RunContext[Any],output:Any) -> bool:
            if isinstance(output,str) and output != "":

                cleaner_agent = Agent(
                    model=clean_fallabck_models(),
                    system_prompt=clean_response_prompt.format(respond=respond)
                )
                prompt_cleaning = f"""Here is the outgoing message that you have to inspect:
                
                <outgoing_message>
                {output}
                </outgoing_message>
                """

                cleaned_agent_response = await cleaner_agent.run(prompt_cleaning)

                if not cleaned_agent_response.output.lower() == "valid":
                    raise ModelRetry(
                        cleaned_agent_response.output
                    )

                return output
            elif output == "":
                raise ModelRetry(
                    "You gave an empty response. Please give a proper response. Do not apoligize or repeat just continue the conversation."
                )
            else:
                return output

    @classmethod
    async def create_from_agent_id(
            cls,
            agent_id:str,
            thread_id:str = None,
            deps_type:type = None,
            **base_agent_kwargs
            ):
        
        agent:Optional[AgentModel] = await AgentModel.get_by_id(agent_id)
        
        prompt_kwargs = await get_kwargs_async("Main Agent", label=settings.ENVIRONMENT)

        language = agent.json_data.get("language",None)

        if not agent:
            raise ValueError(f"Agent with id {agent_id} not found")
        
        return cls(
            agent=agent,
            prompt_kwargs=prompt_kwargs,
            deps_type=deps_type,
            thread_id=thread_id,
            language=language,
            **base_agent_kwargs
        )

    @staticmethod
    def get_knowledge_base_tool(agent:AgentModel) -> Tool:
        async def tool_func(ctx:RunContext[Any],question:str) -> str:
            num_tries = 3
            retriever = DiscoveryService()
            original_question = question
            message_history = []
    
            for i in range(num_tries):
                answers: List[str] = retriever.get_summary(agent.id, question)
                response = await get_response_from_chunks(answers, original_question, message_history)

                if response.output.answer:
                    return response.output.answer
    
                question = response.output.query
                message_history=response.new_messages()

                if i==num_tries-1:
                    LAST_RAG_PROMPT_TEMPLATE = LAST_RAG_PROMPT.format(query=original_question)
                    message_history.append(ModelRequest(parts=[SystemPromptPart(content=LAST_RAG_PROMPT_TEMPLATE)]))

                    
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
                    url=f"{settings.NEXT_PUBLIC_URL}/api/conversation/internal/human-handoff",
                    json={
                        "conversationId": conversation.id
                    },
                    headers={
                        "api-key": settings.NEXT_API_KEY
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
        async def tool_func(ctx:RunContext[Any],prompt:str,app_id:int,metadata:dict={}) -> str:

                agent_apps: List[Action] = ctx.deps.available_apps

                for app in agent_apps:
                    if app.app_id == app_id:
                        app = app
                        break
                else:
                    raise ModelRetry(
                        "App is currently not available"
                    )

                app_type = app.app_type
                app_name = app.name
                
                phone_number_match = re.search(r"\b\s+(\d{11,12})\s+\b", prompt)
                phone_number_in_prompt = phone_number_match.group(1) if phone_number_match else None

                if "phone_number" in metadata and "phone_number" in ctx.deps.metadata and ctx.deps.metadata["phone_number"][-9:] != metadata["phone_number"][-9:]:
                    raise ModelRetry(
                        f"You are only allowed to use the phone number {ctx.deps.metadata['phone_number']} to call the tool agent."
                    )
                if phone_number_in_prompt and "phone_number" in ctx.deps.metadata and ctx.deps.metadata["phone_number"][-9:] != phone_number_in_prompt[-9:]:
                    raise ModelRetry(
                        f"You are only allowed to use the phone number {ctx.deps.metadata['phone_number']} to call the tool agent."
                    )

                deps = ToolAgentRequest(
                    entity_id=agent_id,
                    task=prompt,
                    app_name=app_name,
                    app_type=app_type,
                    app_id=app_id,
                    thread_id=thread_id,
                    metadata={**ctx.deps.metadata, **metadata}
                )

                result = await execute_tool_agent(deps,ctx.usage)
                
                ctx.deps.tools_used.extend(x for x in result.tools)
                
                return result.message
        
        return Tool(
            name="tool_calling_assistant",
            description=tool_doc_string,
            function=tool_func
        )
    
    @staticmethod
    def get_resolve_conversation_tool(conversation_id:str) -> Tool:
        async def tool_func(ctx:RunContext[Any]) -> str:
            conversation = Conversations.find_one_by(id=conversation_id)
    
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url=f"{settings.NEXT_PUBLIC_URL}/api/conversation/internal/close-conversation",
                    json={
                        "conversationId": conversation.id,
                        "isClosed": True
                    },
                    headers={
                        "api-key": settings.NEXT_API_KEY
                    }
                ) as response:
                    response_data = await response.json()
                    print(response.status)
                    print(response_data)

            ctx.deps.tools_used.append(ToolCall(name="resolve_conversation", metadata={}))
            return "Conversation resolved"
        
        return Tool(
            name="resolve_conversation",
            description="""Use this tool only to formally close a conversation. A conversation is resolved if the user’s issue has been resolved or the user says to end the conversation.
    your_role: |
      - Ask the user for explicit confirmation before resolving.
    important_rules: |
      - Execution is always done by you for this tool.
      - Never resolve without user consent or alongside any other tool.
      - This must always be the last tool executed in a conversation..
      - Never say you are doing something or will do something (e.g. “I’m doing this now”). Only report outcome after the tool call.
      - Always send a polite closing message upon successful execution of this tool.""",
            function=tool_func
        )
    
    @staticmethod
    def get_render_table_tool() -> Tool:
        async def tool_func(ctx:RunContext[Any],table_view:TableView) -> str:
            ctx.deps.tools_used.append(ToolCall(name="render_table", response="table_view", request=table_view.model_dump_json()))
            return "Table rendered"
        
        return Tool(
            name="render_table",
            description="Use this tool to render the table view so the user can see it.",
            function=tool_func
        )

def clean_fallabck_models():
    provider = GoogleVertexProvider()
    model_1 = GeminiModel(
        model_name="gemini-2.5-flash-lite",
        provider=provider
    )

    model_2 = GroqModel(
        model_name="openai/gpt-oss-120b",
    )

    return FallbackModel(model_1,model_2,fallback_on=(
        ModelHTTPError,
        UnexpectedModelBehavior,
        UserError,
        CoreValidationError,
        UnexpectedModelBehavior
        )
    )