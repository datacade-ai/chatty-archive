from src.common.database import get_hybrid_search_retriever
from langchain_core.prompts import PromptTemplate
from langchain_openai import ChatOpenAI
from langchain_mongodb.retrievers.hybrid_search import MongoDBAtlasHybridSearchRetriever

class RAGRetrieve:
    def __init__(self,retriever:MongoDBAtlasHybridSearchRetriever,organization:str):
        self.organization = organization
        self.retriever = retriever
        
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.3)

    @classmethod
    async def create(cls,organization:str):
        pre_filter = { "organization": { "$eq":organization } }
        retriever = await get_hybrid_search_retriever(pre_filter=pre_filter)
        return cls(retriever,organization)

    def _clean_query(self,query:str):
        prompt = PromptTemplate.from_template("""
        You have been given a user prompt. The prompt can be in any language, translate it to english.
        Fix all spelling mistakes if any. Respond only with the translated and fixed text and nothing else.
        
        <prompt>
        {query}
        </prompt>
        """)

        response = self.llm.invoke(
            prompt.format(query=query)
        )

        return response.content
    
    def retrieve(self,query:str):
        cleaned_query = self._clean_query(query)
        
        docs = self.retriever.invoke(cleaned_query)

        return docs
