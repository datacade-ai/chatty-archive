from llama_cloud.client import AsyncLlamaCloud
import os

class IndexInitializer:
    def __init__(self):
        self.client = AsyncLlamaCloud(token=os.getenv("LLAMA_CLOUD_API_KEY"))

    async def run_pipe(self,pipe_id:str):
        await self.client.pipelines.sync_pipeline(pipe_id)
        return True
