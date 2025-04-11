from langgraph.graph import StateGraph, START, END
from src.agent.multi_modal_agent.state import MultiModalAgentState
from src.agent.multi_modal_agent.nodes import (
    memory_extraction_node,
    router_node,
    memory_injection_node,
    conversation_node,
    image_node,
    audio_node,
    summarize_conversation_node,
    check_thread_exists,
    composio_node,
    save_thread_node
)
from src.agent.multi_modal_agent.edge import (
    select_workflow,
    should_summarize_conversation,
)

def graph_builder() -> StateGraph:
    g = StateGraph(MultiModalAgentState)
    
    # Add all nodes
    g.add_node("check_thread_exists", check_thread_exists)
    g.add_node("memory_extraction_node", memory_extraction_node)
    g.add_node("router_node", router_node)
    g.add_node("memory_injection_node", memory_injection_node)
    g.add_node("conversation_node", conversation_node)
    g.add_node("composio_node", composio_node)
    g.add_node("image_node", image_node)
    g.add_node("audio_node", audio_node)
    g.add_node("save_thread_node", save_thread_node)
    g.add_node("summarize_conversation_node", summarize_conversation_node)

    # First extract memories from user message
    g.add_edge(START, "check_thread_exists")

    # Then determine response type
    g.add_edge("check_thread_exists","memory_extraction_node")
    g.add_edge("memory_extraction_node", "router_node")

    # Then inject both context and memories
    g.add_edge("router_node", "memory_injection_node")

    # Then proceed to appropriate response node
    g.add_conditional_edges("memory_injection_node", select_workflow)

    # Check for summarization after any response
    g.add_edge("conversation_node", "composio_node")
    g.add_conditional_edges("composio_node", should_summarize_conversation)
    g.add_conditional_edges("image_node", should_summarize_conversation)
    g.add_conditional_edges("audio_node", should_summarize_conversation)
    g.add_edge("summarize_conversation_node", "save_thread_node")

    g.add_edge("save_thread_node", END)

    return g

graph = graph_builder().compile()
