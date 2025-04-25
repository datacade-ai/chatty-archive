from llama_index.indices.managed.llama_cloud import LlamaCloudIndex
from llama_index.core.vector_stores import (
    MetadataFilter,
    MetadataFilters,
    FilterOperator,
)
from src.settings import settings

class Retriever:
    def __init__(self):
        self.index = LlamaCloudIndex(
            name=settings.LLAMA_INDEX_NAME,
            project_name="Default",
            organization_id=settings.LLAMA_ORGANIZATION_ID,
            api_key=settings.LLAMA_CLOUD_API_KEY,
        )
    
    def __get_params(self,agent_id:str):
        bucket_name = settings.AWS_S3_BUCKET

        filters = MetadataFilters(
            filters=[
                MetadataFilter(
                    key="file_path", operator=FilterOperator.TEXT_MATCH, value=f"{bucket_name}/{agent_id}"
                ),
            ]
        )

        return {
            "dense_similarity_top_k":3,
            "sparse_similarity_top_k":3,
            "alpha":0.5,
            "enable_reranking":True, 
            "rerank_top_n":3,
            "filters":filters
        }
    
    def __get_retriever(self,agent_id:str):
        return self.index.as_retriever(**self.__get_params(agent_id))
    
    def __get_query_engine(self,agent_id:str):
        return self.index.as_query_engine(**self.__get_params(agent_id))
    
    async def ask(self, query:str,agent_id:str):
        return await self.__get_query_engine(agent_id).aquery(query)

    async def search(self,query:str,agent_id:str):
        return await self.__get_retriever(agent_id).aretrieve(query)
