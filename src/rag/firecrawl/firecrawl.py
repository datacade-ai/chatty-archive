from firecrawl import FirecrawlApp
from typing import List
from src.rag.storage_manager import StorageManager
from src.common.supabase_async_client import SupbasebaseAsyncClient
from variables import FIRECRAWL_API_KEY,FASTAPI_URL
from src.common.models.knowledge_bases import KnowledgeBaseCreate, KnowledgeBases
app = FirecrawlApp(api_key=FIRECRAWL_API_KEY)

def scrape_batch_urls(urls: List[str],user_id: str,organization_id: str,agent_id: str):
    knowledge_bases: List[KnowledgeBases] = []

    for url in urls:
        filename = f"{url.replace('://', '_').replace('/', '_')}.html"
        knowledge_base_object = KnowledgeBaseCreate(
            organization_id=organization_id,
            user_id=user_id,
            name=filename,
            status="pending",
            agent_id=agent_id
        )
        knowledge_bases.append( KnowledgeBases.save_knowledge_base(knowledge_base_object) )


    batch_scrape = app.async_batch_scrape_urls(
        urls=urls,
        formats=["rawHtml"],
        only_main_content=True,
        webhook = {
            "url": f"{FASTAPI_URL}/knowledge-base/firecrawl/webhook",
            "metadata": {
                 "user_id": user_id,
                 "agent_id": agent_id,
                 "organization_id": organization_id
            },
            "events": ["started", "page", "completed"]
        }
    )
    
    return batch_scrape, knowledge_bases


async def process_scraped_page(user_id: str,organization_id: str,agent_id:  str,data: list[dict],type: str):

    if type != "batch_scrape.page":
        return

    storage_manager = StorageManager(agent_id)
    url = data[0].get("metadata",{}).get("sourceURL",None)
    filename = f"{url.replace('://', '_').replace('/', '_')}.html"
    html  = "\n".join([d.get("rawHtml", "") for d in data])

    storage_manager.upload_bytes(
        file_bytes=html,
        filename=filename,
        content_type="text/html"
    )

    KnowledgeBases.mark_knowledge_base_completed(agent_id,filename)

    await SupbasebaseAsyncClient.send_message_to_channel(channel_name=f"notification-{user_id}",message={
        "message": "URL scraped successfully",
        "url": url,
        "name":filename,
        "agent_id": agent_id,
        "user_id": user_id
    })
