from firecrawl import FirecrawlApp
from typing import List
from src.rag.storage_manager import StorageManager
from src.common.supabase_async_client import SupbasebaseAsyncClient
from variables import FIRECRAWL_API_KEY,FASTAPI_URL

app = FirecrawlApp(api_key=FIRECRAWL_API_KEY)

def scrape_batch_urls(urls: List[str],user_id: str,agent_id: str):

    batch_scrape = app.async_batch_scrape_urls(
        urls=urls,
        formats=["rawHtml"],
        only_main_content=True,
        webhook = {
            "url": f"{FASTAPI_URL}/knowledge-base/firecrawl/webhook",
            "metadata": {
                 "user_id": user_id,
                 "agent_id": agent_id
            },
            "events": ["started", "page", "completed"]
        }
    )
    
    return batch_scrape


async def process_scraped_page(user_id: str,agent_id:  str,data: list[dict],type: str):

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

    await SupbasebaseAsyncClient.send_message_to_channel(channel_name=f"notification-{user_id}",message={
        "message": "URL scraped successfully",
        "url": url,
        "name":filename,
        "agent_id": agent_id,
        "user_id": user_id
    })
