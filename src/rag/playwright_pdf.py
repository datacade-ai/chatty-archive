from playwright.async_api import async_playwright
import asyncio
from typing import List
import psutil
import os
from src.rag.storage_manager import StorageManager
from src.rag.pydantic_models import UploadResponse
import logfire
import logging
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def log_memory_usage(stage: str, url: str = ""):
    process = psutil.Process(os.getpid())
    memory_info = process.memory_info()
    timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    print(f"[{timestamp}] MEMORY USAGE: {stage}")
    print(f"  RSS: {memory_info.rss / 1024 / 1024:.2f} MB")
    print(f"  VMS: {memory_info.vms / 1024 / 1024:.2f} MB")
    print(f"  Memory %: {process.memory_percent():.1f}%")
    if url:
        print(f"  URL: {url}")
    print("---")

async def scroll_to_bottom(page, step=200, delay=200):
    # Simple slow scroll from top to bottom
    total_height = await page.evaluate("() => document.body.scrollHeight")
    current_position = 0
    
    while current_position < total_height:
        await page.evaluate(f"window.scrollBy(0, {step})")
        current_position += step
        await asyncio.sleep(delay / 1000)  # Convert delay to seconds

async def url_to_pdf_bytes(url: str) -> bytes:
    log_memory_usage("Before browser launch", url)
    async with async_playwright(
    ) as p:
        browser = await p.chromium.launch(
            args=[
                '--disable-gpu',
                '--no-sandbox',
                '--disable-dev-shm-usage',
                '--disable-setuid-sandbox',
                '--disable-web-security',
                '--disable-features=IsolateOrigins,site-per-process',
                '--disable-site-isolation-trials'
            ]
        )
        log_memory_usage("After browser launch", url)
        
        page = await browser.new_page(viewport={"width": 1440, "height": 900})
        log_memory_usage("After page creation", url)
        
        # Wait for both network idle and page load
        try:
            await page.goto(url)
            await page.emulate_media(media='screen')
            
            # Add logging to check page state
            title = await page.title()
            logfire.info(f"Page title: {title}")
            
            # Check if page is accessible
            content = await page.content()
            if not content:
                logfire.error(f"Page content is empty for URL: {url}")
                raise Exception("Page content is empty")
                
        except Exception as e:
            logfire.error(f"Error loading page {url}: {str(e)}")
            raise
        
        # Scroll and wait for content to load
        await scroll_to_bottom(page)
        log_memory_usage("After page load and scroll", url)

        pdf_bytes = await page.pdf(
            width="800px",
            height="1000px",
            print_background=True,
            margin={'top': '0.1in', 'bottom': '0.1in', 'left': '0.1in', 'right': '0.1in'},
            scale=0.7  # More aggressive scale reduction
        )

        log_memory_usage("After PDF generation", url)

        await browser.close()
        log_memory_usage("After browser close", url)
        return pdf_bytes

async def process_url(url, storage_manager: StorageManager):
    log_memory_usage(f"Starting processing URL: {url}", url)
    pdf_bytes = await url_to_pdf_bytes(url)
    filename = f"{url.replace('://', '_').replace('/', '_')}.pdf"

    key = storage_manager.upload_bytes(
        file_bytes=pdf_bytes,
        filename=filename,
        content_type="application/pdf"
    )
    
    log_memory_usage(f"After processing URL: {url}", url)

    return UploadResponse(
        id=key,
        message="Document uploaded successfully",
        file_name=filename,
        file_size=len(pdf_bytes),
        file_type="application/pdf"
    )

async def url_to_pdf_bytes_list(agent_id: str, urls: List[str]) -> List[UploadResponse]:
    storage_manager = StorageManager(agent_id)
    results = []
    log_memory_usage("Starting URL processing list")

    semaphore = asyncio.Semaphore(5)
    
    async def process_with_semaphore(url):
        async with semaphore:
            try:
                return await process_url(url, storage_manager)
            except Exception as e:
                logfire.error("Error processing URL {url}: {error}", url=url, error=str(e))
                return None

    tasks = [ process_with_semaphore(url) for url in urls ]
    results = await asyncio.gather(*tasks)
    results = [ r for r in results if r is not None ]

    log_memory_usage("Finished URL processing list")
    return results