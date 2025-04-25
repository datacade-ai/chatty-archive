from llama_cloud.client import AsyncLlamaCloud
from llama_cloud.types import (
        CloudS3DataSource, 
        PipelineCreate,
        PipelineDataSourceCreate
    )
import os
from src.settings import settings

class IndexInitializer:
    def __init__(self):
        self.client = AsyncLlamaCloud(token=os.getenv("LLAMA_CLOUD_API_KEY"))

    async def get_source(self):
        ds = {
            'name': 's3',
            'source_type': 'S3',
            'component': CloudS3DataSource(
                bucket=os.getenv("AWS_S3_BUCKET"),
                aws_access_id=os.getenv("AWS_ACCESS_KEY_ID"),
                aws_access_secret=os.getenv("AWS_SECRET_ACCESS_KEY")
                )
        }

        data_source = await self.client.data_sources.upsert_data_source(
                request=ds,
                project_id=os.getenv("LLAMA_CLOUD_PROJECT_ID")
            )

        return data_source
    
    def get_embedding_config(self):
        embedding_config = {
            'type': 'OPENAI_EMBEDDING',
            'component': {
                'api_key': os.getenv("OPENAI_API_KEY"), 
                'model_name': settings.LLAMA_EMBEDDING_MODEL_NAME 
            }
        }
        return embedding_config

    def get_transformation_config(self):
        transform_config = {
            'mode': 'auto',
            'config': {
                'chunk_size': settings.LLAMA_CHUNK_SIZE, 
                'chunk_overlap': settings.LLAMA_CHUNK_OVERLAP 
            }
        }
        return transform_config
    
    async def creating_pipeline(self):
        # sink = await get_sink()
        pipeline = PipelineCreate(
            name=settings.LLAMA_INDEX_NAME,
            embedding_config=self.get_embedding_config(),
            transform_config=self.get_transformation_config(),
            data_sink_id=None
        )
        
        pipe = await self.client.pipelines.upsert_pipeline(request=pipeline)
        ds = await self.get_source()
        await self.client.pipelines.add_data_sources_to_pipeline(
            pipeline_id=pipe.id,
            request=[
                PipelineDataSourceCreate(
                    data_source_id=ds.id
                )
            ]
            )
        return pipe
    
    async def run(self):
        pipe = await self.creating_pipeline()
        await self.client.pipelines.sync_pipeline(pipe.id)
        os.environ["ACTIVE_PIPELINE_ID"] = pipe.id
        return pipe

    async def run_pipe(self,pipe_id:str):
        await self.client.pipelines.sync_pipeline(pipe_id)
        return True
