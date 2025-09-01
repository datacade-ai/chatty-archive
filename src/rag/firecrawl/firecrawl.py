from typing import List
from src.rag.storage_manager import StorageManager
from src.common.supabase_async_client import SupbasebaseAsyncClient
from src.common.models.knowledge_bases import KnowledgeBaseCreate, KnowledgeBases
from src.settings import settings

def get_firecrawl_app():
    try:
        from firecrawl import FirecrawlApp
    except Exception as exc:
        raise RuntimeError(f"Firecrawl is not available or incompatible: {exc}")
    return FirecrawlApp(api_key=settings.FIRECRAWL_API_KEY)

def sanitize_url_to_filename(url: str) -> str:
    filename = url.replace('://', '_').replace('/', '_')
    if not filename.endswith('.html'):
        filename += '.html'
    return filename

def scrape_batch_urls(urls: List[str],user_id: str,organization_id: str,agent_id: str):
    app = get_firecrawl_app()
    response = app.async_batch_scrape_urls(
        urls=urls,
        formats=["rawHtml"],
        only_main_content=True,
        webhook = {
            "url": f"{settings.FASTAPI_URL}/knowledge-base/firecrawl/webhook",
            "metadata": {
                 "user_id": user_id,
                 "agent_id": agent_id,
                 "organization_id": organization_id
            },
            "events": ["started", "page", "completed"]
        }
    )

    print("firecrawl response...",response)

    for url in urls:
        filename = sanitize_url_to_filename(url)
        knowledge_base_object = KnowledgeBaseCreate(
            organization_id=organization_id,
            user_id=user_id,
            name=f"{agent_id}/{filename}",
            status="pending",
            agent_id=agent_id
        )
        KnowledgeBases.save_knowledge_base(knowledge_base_object)


async def process_scraped_page(user_id: str,agent_id:  str,data: list[dict],type: str):

    if type != "batch_scrape.page":
        return

    storage_manager = StorageManager(agent_id)
    url = data[0].get("metadata",{}).get("sourceURL",None)
    filename = sanitize_url_to_filename(url)
    key = f"{agent_id}/{filename}"
    html  = "\n".join([d.get("rawHtml", "") for d in data])

    storage_manager.upload_bytes(
        file_bytes=html,
        filename=key
    )

    KnowledgeBases.mark_knowledge_base_completed(agent_id,key)

    await SupbasebaseAsyncClient.send_message_to_channel(channel_name=f"notification-{user_id}",message={
        "message": "URL scraped successfully",
        "url": url,
        "name":key,
        "agent_id": agent_id,
        "user_id": user_id
    })