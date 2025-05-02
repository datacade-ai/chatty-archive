from langgraph.graph import StateGraph, START, END
from src.agent.multi_modal_agent.state import MultiModalAgentState
from src.agent.multi_modal_agent.nodes import (
    memory_extraction_node,
    router_node,
    memory_injection_node,
    conversation_node,
    summarize_conversation_node,
    check_thread_exists,
    save_thread_node
)
from src.agent.multi_modal_agent.edge import (
    should_summarize_conversation,
    should_store_and_extract_memories
)

def graph_builder() -> StateGraph:
    g = StateGraph(MultiModalAgentState)
    
    g.add_node("check_thread_exists", check_thread_exists)
    g.add_node("memory_extraction_node", memory_extraction_node)
    g.add_node("router_node", router_node)
    g.add_node("memory_injection_node", memory_injection_node)
    g.add_node("conversation_node", conversation_node)
    g.add_node("save_thread_node", save_thread_node)
    g.add_node("summarize_conversation_node", summarize_conversation_node)

    g.add_edge(START, "check_thread_exists")

    intermediate_nodes = ["memory_extraction_node", "memory_injection_node", "conversation_node"]
    g.add_conditional_edges("check_thread_exists", should_store_and_extract_memories, intermediate_nodes)
    
    g.add_edge("memory_extraction_node", "conversation_node")
    g.add_edge("memory_injection_node", "conversation_node")

    g.add_conditional_edges("conversation_node", should_summarize_conversation)
    g.add_edge("summarize_conversation_node", "save_thread_node")

    g.add_edge("save_thread_node", END)

    return g

graph = graph_builder().compile()
