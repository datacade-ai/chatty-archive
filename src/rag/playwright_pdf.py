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

async def scroll_to_bottom(page, step=5000, delay=20, max_attempts=2):
    # First try to jump directly to bottom
    await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    await asyncio.sleep(0.1)  # Small wait to let content load
    
    # Check if we're actually at the bottom
    is_at_bottom = await page.evaluate("""
        () => {
            return window.innerHeight + window.scrollY >= document.body.scrollHeight;
        }
    """)
    
    if is_at_bottom:
        return
        
    # If not at bottom, use faster incremental scrolling
    previous_height = await page.evaluate("() => document.body.scrollHeight")
    unchanged_count = 0
    attempt = 0
    
    while unchanged_count < max_attempts:
        await page.evaluate(f"window.scrollBy(0, {step})")
        await asyncio.sleep(delay / 1000)
        new_height = await page.evaluate("() => document.body.scrollHeight")
        attempt += 1
        
        if new_height == previous_height:
            unchanged_count += 1
        else:
            unchanged_count = 0
        previous_height = new_height

async def url_to_pdf_bytes(url: str) -> bytes:
    log_memory_usage("Before browser launch", url)
    async with async_playwright() as p:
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
        await page.goto(url, wait_until='networkidle', timeout=30000)
        await page.emulate_media(media='screen')
  
        # Wait for any dynamic content to load
        await page.wait_for_load_state('domcontentloaded')
        await page.wait_for_load_state('networkidle')
        
        # Scroll and wait for content to load
        await scroll_to_bottom(page)
        await page.wait_for_load_state('networkidle')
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