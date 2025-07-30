from pydantic_ai.agent import Agent
from src.common.models.conversations import Conversations
from pydantic_ai.messages import ModelMessagesTypeAdapter
from src.models.message_history import MessagesHistory
from src.agent.base.prompts import get_kwargs
from src.settings import settings
from pydantic import BaseModel,Field
from typing import Literal,Optional
from src.common.models.tags import Tags
from jinja2 import Template


class TagsModel(BaseModel):
    tagName:str = Field(description="A tag for the conversation")
    subTags:list[str] = Field(description="A list of subtags for the conversation")

class AgentSummary(BaseModel):
    summary:Optional[str] = Field(description="A summary of the conversation",default="")
    tags:list[TagsModel] = Field(description="A list of tags that the convbersation can be categorized into")
    sentiment:Optional[Literal["positive","negative","neutral"]] = Field(description="The sentiment of the conversation",default=None)

class AgentResponse(BaseModel):
    summary:str = Field(description="A summary of the conversation")
    tags:list[int] = Field(description="The id next to the tags that you want to assign to the conversation")
    sentiment:Literal["positive","negative","neutral"] = Field(description="The sentiment of the conversation")

async def summarize_conversation(conversation_id:str) -> AgentSummary:
    messages_history = await MessagesHistory.find_one(MessagesHistory.thread_id == conversation_id)
    conversation = Conversations.get_conversation(conversation_id)
    print(conversation)
    tags = Tags.find_by(agent_id=conversation.agent_id)

    if messages_history is None:
        return AgentSummary(
            summary=conversation.summary,
            tags=[TagsModel(tagName=x.get("tag_name"),subTags=x.get("subtags")) for x in conversation.conversation_tags],
            sentiment=conversation.sentiment
        )
    
    assert conversation is not None, "Conversation not found"

    kwargs = get_kwargs("summarize",label=settings.ENVIRONMENT)

    template = Template(kwargs.get("system_prompt"),trim_blocks=True,lstrip_blocks=True)
    subtag_list = []
    for tag in tags:
        subtag_list.extend(tag.subtags)
    system_prompt = template.render(
        tags=subtag_list
    )

    agent = Agent(
        model=kwargs.get("model"),
        result_type=AgentResponse
    )

    result = await agent.run(
        system_prompt,
        message_history=ModelMessagesTypeAdapter.validate_python(messages_history.messages)
    )

    return_tags:list[TagsModel] = []
    for current_subtag in result.data.tags:
        current_subtag_value = subtag_list[current_subtag-1]

        selected_tag = next(filter(lambda tag: current_subtag_value in tag.subtags , tags),None)
        selected_tag_exists = next(filter(lambda tag: tag.tagName == selected_tag.tag_name , return_tags),None)
        
        if selected_tag is not None and selected_tag_exists is None:
            return_tags.append(TagsModel(tagName=selected_tag.tag_name,subTags=[current_subtag_value]))
        elif selected_tag is not None and selected_tag_exists is not None:
            selected_tag_exists.subTags.append(current_subtag_value)
        else:
            return_tags.append(TagsModel(tagName=current_subtag_value,subTags=[]))

    return_data = AgentSummary(
        summary=result.data.summary,
        tags=return_tags,
        sentiment=result.data.sentiment
    )

    return return_data
