from playwright.async_api import async_playwright
import asyncio
from typing import List
from src.rag.storage_manager import StorageManager
from src.rag.pydantic_models import UploadResponse

async def scroll_to_bottom(page, step=500, delay=200, max_attempts=10):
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
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1440, "height": 900})
        await page.goto(url, wait_until='load')
        await page.emulate_media(media='screen')
  
        await asyncio.sleep(2)
        await scroll_to_bottom(page)

        pdf_bytes = await page.pdf(
            width="1440px",
            height="2000px",
            print_background=True,
            margin={'top': '0.4in', 'bottom': '0.4in', 'left': '0.4in', 'right': '0.4in'},
            scale=1
        )

        await browser.close()
        return pdf_bytes

async def process_url(url, storage_manager: StorageManager):
    pdf_bytes = await url_to_pdf_bytes(url)
    filename = f"{url.replace('://', '_').replace('/', '_')}.pdf"

    key = storage_manager.upload_bytes(
        file_bytes=pdf_bytes,
        filename=filename,
        content_type="application/pdf"
    )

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

    tasks = [process_url(url, storage_manager) for url in urls]
    results = await asyncio.gather(*tasks)
    return results