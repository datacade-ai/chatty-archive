from pydantic import BaseModel,Field
from pydantic_ai import Agent
from typing import List
from src.agent.base.prompts import get_kwargs
from src.settings import settings
from src.agent.summarize import TagsModel

class TagsList(BaseModel):
    tags: List[TagsModel] = Field(description="The list of tags for the description")

async def create_tags_from_description(description:str) -> TagsList:
    prompt = get_kwargs("generate tags",label=settings.ENVIRONMENT,input_variables={"description":description})
    
    agent = Agent(
        model=prompt.get("model"),
        system_prompt=prompt.get("system_prompt"),
        result_type=TagsList
    )
    
    result = await agent.run(description)
    
    return result.data