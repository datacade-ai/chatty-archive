from pydantic_ai.agent import Agent
from src.common.models.conversations import Conversations
from pydantic_ai.messages import ModelMessagesTypeAdapter
from src.models.message_history import MessagesHistory
from src.agent.base.prompts import get_kwargs
from src.settings import settings
from pydantic import BaseModel,Field
from typing import Literal
from src.common.models.tags import Tags
from jinja2 import Template


class TagsModel(BaseModel):
    tagName:str = Field(description="A tag for the conversation")
    subTags:list[str] = Field(description="A list of subtags for the conversation")

class AgentSummary(BaseModel):
    summary:str = Field(description="A summary of the conversation")
    tags:list[TagsModel] = Field(description="A list of tags for the conversation")
    sentiment:Literal["positive","negative","neutral"] = Field(description="The sentiment of the conversation")

async def summarize_conversation(conversation_id:str) -> AgentSummary:
    messages_history = await MessagesHistory.find_one(MessagesHistory.thread_id == conversation_id)
    conversation = Conversations.find_one_by(id=conversation_id)
    tags = Tags.find_by(agent_id=conversation.agent_id)

    assert messages_history is not None, "AI has no memory of this conversation"
    assert conversation is not None, "Conversation not found"

    kwargs = get_kwargs("summarize",label=settings.ENVIRONMENT)

    template = Template(kwargs.get("system_prompt"),trim_blocks=True,lstrip_blocks=True)
    
    system_prompt = template.render(
        tags=tags
    )

    agent = Agent(
        model=kwargs.get("model"),
        result_type=AgentSummary
    )

    result = await agent.run(
        system_prompt,
        message_history=ModelMessagesTypeAdapter.validate_python(messages_history.messages)
    )
    
    return result.data
