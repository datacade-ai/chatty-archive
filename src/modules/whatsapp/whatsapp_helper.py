import httpx
from io import BytesIO
from pydub import AudioSegment
from tempfile import TemporaryFile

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

async def download_media(media_url, access_token,media_type:str):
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
            if media_type == "audio":
                return convert_ogg_to_wav(response.content)
            else:
                return BytesIO(response.content)
        else:
            print("Failed to download media: ",response.status_code,response.text)
            raise Exception(f"Failed to download media: {response.status_code} - {response.text}")

def convert_ogg_to_wav(content:bytes):
    with TemporaryFile('wb+',suffix='.ogg') as temp_file:
        temp_file.write(content)
        temp_file.seek(0)
        audio = AudioSegment.from_file_using_temporary_files(temp_file)
        wav_file = BytesIO()
        audio.export(wav_file,format='wav')
        wav_file.seek(0)
        return wav_file