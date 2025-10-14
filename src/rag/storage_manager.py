import hashlib
from fastapi import UploadFile
from typing import BinaryIO
import json
from src.rag.gcp.gcp_bucket import GCSManager

class StorageManager:
    def __init__(self,agent_id: str):
        self.gcs_manager = GCSManager()
        self.agent_id = agent_id

    def hash_file(self, file: BinaryIO):
        content = file.read()
        file.seek(0)  
        return hashlib.sha256(content).hexdigest()
    
    def create_key(self, file: UploadFile):
        return f"{self.agent_id}/{self.hash_file(file.file)}:{file.filename}"
    
    def get_metadata(self, file: UploadFile):
        return {
            "filename": file.filename,
            "content_type": file.content_type,
            "size": str(file.size),
            "agent_id": self.agent_id
        }

    def upload_file(self, file: UploadFile):
        key = self.create_key(file)
        content = file.file.read() 
        file.file.seek(0)  
        self.gcs_manager.upload_file(content, key)
        return key

    def upload_bytes(self, file_bytes: bytes, filename: str):
        self.gcs_manager.upload_file(file_bytes, filename)
        return filename
    
    def delete_file(self, key: str):
        return self.gcs_manager.delete_file(key)
    
    def list_files(self):
        return self.gcs_manager.list_files(self.agent_id)

    def upload_metadata_file(self, filename: str):
        metadata = {
            "metadataAttributes": {
                "agent_id": self.agent_id
            }
        }
        metadata_bytes = json.dumps(metadata).encode("utf-8")
        key = f"{filename}.metadata.json"
        self.gcs_manager.upload_file(metadata_bytes, key)
        return key