from typing import List, Optional
from pydantic import BaseModel

class CustomInstructions(BaseModel):
    tone_prompt: Optional[str]
    emoji_prompt: Optional[str]
    length_prompt: Optional[str]
    fallback_prompt: Optional[str]


class Personality(BaseModel):
    bot_identity: str
    tone_style: str
    understands_languages: List[str]
    responds_languages: List[str]
    emoji_usage_policy: str
    response_length_preference: str
    fallback_message: str
    fallback_behavior: str
    custom_instructions: CustomInstructions


class LogicFlowItem(BaseModel):
    condition: str
    action_type: str
    instruction: Optional[str]


class Scenario(BaseModel):
    id: str
    name: str
    trigger_description: str
    logic_flow: List[LogicFlowItem]


class ConfigRoot(BaseModel):
    personality: Personality
    scenarios: List[Scenario]
