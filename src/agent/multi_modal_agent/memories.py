from typing import List
from src.common.database import get_hybrid_search_retriever, get_memories_vector_store
from langchain_mongodb.retrievers.hybrid_search import MongoDBAtlasHybridSearchRetriever
from langchain_mongodb.vectorstores import MongoDBAtlasVectorSearch
from pydantic_ai import Agent
from src.agent.multi_modal_agent.prompts import MEMORY_ANALYSIS_PROMPT
from langchain_core.documents import Document
 
class MemoryManager:

    def __init__(
            self,
            retriever:MongoDBAtlasHybridSearchRetriever,
            loader:MongoDBAtlasVectorSearch,
            uuid:str
            ):
        self.retriever:MongoDBAtlasHybridSearchRetriever = retriever
        self.loader:MongoDBAtlasVectorSearch = loader
        self.uuid:str = uuid

    @classmethod
    async def create(cls,uuid:str):
        """ 
        Take a thread id and return a memory manager for that thread
        """
        pre_filter = { "uuid": { "$in":[uuid] } }
        retriever = await get_hybrid_search_retriever(pre_filter=pre_filter,type="memories")
        loader = await get_memories_vector_store()
        return cls(retriever,loader,uuid)
    
    async def extract_and_save_memories(self,query:str):
        """
        Extract memories from the query
        """
        selected_memories = await self.__extract_memories(query)

        await self.loader.aadd_texts(
            texts=selected_memories,
            metadatas=[{"uuid":self.uuid}]
        )

    async def __extract_memories(self,query:str):
        agent = Agent(
            model="groq:llama-3.3-70b-versatile",
            system_prompt=MEMORY_ANALYSIS_PROMPT,
            result_type=List[str]
        )

        try:
            result = await agent.run(f"Extract memories from the following query if present: {query}")
            return result.data
        except Exception as e:
            print(f"Memory extraction failed: {e}")
            return []  # Return empty list on failure

    async def retrieve_memories(self,query:str) -> List[Document]:
        """
        Retrieve memories from the database
        """
        memories = await self.retriever.ainvoke(query)
        return memories
    
    def format_memories_for_prompt(self, memories: List[Document]) -> str:
        """Format retrieved memories as bullet points."""
        if len(memories) == 0:
            return ""
        return "\n".join(f"- {memory.page_content}" for memory in memories)