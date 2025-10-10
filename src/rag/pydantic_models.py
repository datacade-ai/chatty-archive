from pydantic import BaseModel
from typing import List

class SaveUrlsRequest(BaseModel):
    user_id: str
    agent_id: str
    organization_id: str
    urls: List[str]

class UploadResponse(BaseModel):
    id: str
    message: str
    file_name: str
    file_size: int
    file_type: str

class DeleteFileRequest(BaseModel):
    id: str
    name: str
    agent_id: str
