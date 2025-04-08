from langgraph.graph import START, StateGraph, END
from src.rag.rag_retrieve import RagRetrieve
from pydantic_ai import Agent
from typing import Optional
from typing_extensions import TypedDict
from pydantic import Field
import logfire
from typing import List
from langchain_core.documents import Document


class ValidatedData(TypedDict):
    is_valid: bool = Field(description="return True if the returned data from RAG search answers the query, otherwise return False")
    summary_answer: Optional[str] = Field(
        description="if the returned data from RAG search answers the query, return a summary of the data that answers the user query",
        default=None
    )
    new_query: Optional[str] = Field(
        description="if the returned data from RAG search does not answer the query, return rephrased query",
        default=None
    )

class State(TypedDict):
    query: str
    description: str
    end: bool
    count: int
    knowledge_bases: List[str]
    organization: str

async def get_data(state: State):
    """Get data from RAG system and validate/improve the query if needed."""
    logfire.info(f"Processing query for contract information: {state['query']} for organization: {state['organization']}")
    
    retriever = await RagRetrieve.create(state["knowledge_bases"])
    matches:List[Document] =  retriever.retrieve(state["query"])
    
    description = ""
    for match in matches:
        description += match.page_content + "\n\n"
    
    if not description.strip():
        logfire.info("No matching contract data found for query")
        return {
            "query": state["query"],
            "description": description,
            "count": state["count"] + 1
        }
    
    return {
        "query": state["query"],
        "description": description,
        "count": state["count"]
    }

async def validate_data(state: State):
    """Validate if the retrieved data answers the query, generate better query if needed."""
    query = state["query"]
    description = state["description"]
    
    agent = Agent(
        model="openai:gpt-4o-mini",
        system_prompt= (
            "The user has a query using which a search was run on a RAG system."
            "Your job is to read the query and the returned data from the rag system and validate it."
            "if the data is valid return a summary of the data that answers the user query"
            "if the data is not valid rephrase the user query and return it"
        ),
        result_type=ValidatedData,
    )

    query = f"""
    <query>
    {query}
    </query>

    <description>
    {description}
    </description>
    """

    response = await agent.run(query)

    if state["count"] > 3:
        logfire.info("Max retries reached - unable to find relevant contract information")
        return {
            "end": True,
            "description": "I apologize, but I couldn't find specific contract information to answer your question. Could you please ask about a different aspect of the contract?"
        }

    if response.data["is_valid"]:
        logfire.info("Found relevant contract information")
        logfire.debug(f"Summary: {response.data['summary_answer']}")
        return {
            "description": response.data["summary_answer"], 
            "end": True,
        }
    else:
        logfire.info("Refining search query for better contract information")
        logfire.debug(f"New query: {response.data['new_query']}")
        return {
            "query": response.data["new_query"], 
            "end": False, 
            "count": state["count"] + 1
        }

async def end_or_continue(state: State):
    if state["end"]:
        return "end"
    else:
        return "continue"

async def get_data_for_organization(knowledge_bases:List[str], query:str, organization:str):
    state = State({
        "query": query,
        "description": "",
        "end": False,
        "count": 0,
        "knowledge_bases": knowledge_bases,
        "organization": organization
    })

    graph = StateGraph(State)
    
    # Add nodes for data retrieval and validation
    graph.add_node("get_data", get_data)
    graph.add_node("validate_data", validate_data)
    graph.add_node("end_or_continue", end_or_continue)
    
    # Set up the flow
    graph.add_edge(START, "get_data")
    graph.add_edge("get_data", "validate_data")
    graph.add_conditional_edges(
        "validate_data",
        end_or_continue,
        {
            "end": END,
            "continue": "get_data"
        }
    )
    
    # Compile and run the graph
    app = graph.compile()
    result = await app.ainvoke(state)
    return result["description"]