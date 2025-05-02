from typing_extensions import Literal

from src.agent.multi_modal_agent.state import MultiModalAgentState
from src.settings import settings
from src.agent.utils import parse

def should_summarize_conversation(
    state: MultiModalAgentState,
) -> Literal["summarize_conversation_node", "save_thread_node"]:
    messages = parse(state["messages"])
    print("the conversation has",len(messages),"messages")
    if len(messages) > settings.TOTAL_MESSAGES_SUMMARY_TRIGGER:
        return "summarize_conversation_node"

    return "save_thread_node"


def select_workflow(
    state: MultiModalAgentState,
) -> Literal["conversation_node", "image_node", "audio_node"]:
    workflow = state["workflow"]

    if workflow == "image":
        return "image_node"

    elif workflow == "audio":
        return "audio_node"

    else:
        return "conversation_node"

def should_store_and_extract_memories(
    state: MultiModalAgentState,
) -> Literal["memory_injection_node", "memory_extraction_node", "conversation_node"]:
    memory_enabled = False # TODO: get this from the agent settings
    if memory_enabled:
        return ["memory_injection_node", "memory_extraction_node"]
    else:
        return "conversation_node"
