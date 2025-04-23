import httpx
from io import BytesIO

async def get_media_url(media_id, access_token):
    """
    Retrieves the media URL for the given media ID using Facebook/WhatsApp Graph API.
    """
    url = f"https://example.invalid{media_id}"
    headers = {
        "Authorization": f"Bearer {access_token}"
    }
    async with httpx.AsyncClient() as client:
        response = await client.get(url, headers=headers)
        if response.status_code == 200:
            media_info = response.json()
            return media_info.get("url")
        else:
            raise Exception(f"Failed to get media URL: {response.status_code} - {response.text}")

async def download_media(media_url, access_token):
    """
    Downloads the media content from the provided media URL.
    """
    if not media_url:
        raise ValueError("Media URL is not provided")
    headers = {
        "Authorization": f"Bearer {access_token}"
    }
    async with httpx.AsyncClient() as client:
        response = await client.get(media_url, headers=headers)
        if response.status_code == 200:
            return BytesIO(response.content)
        else:
            raise Exception(f"Failed to download media: {response.status_code} - {response.text}")
