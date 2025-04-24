from src.rag.s3_manager import S3Manager
import hashlib
from fastapi import UploadFile
from typing import BinaryIO

class StorageManager:
    def __init__(self,agent_id: str):
        self.s3_manager = S3Manager()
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
        self.s3_manager.upload_file(content, key, self.get_metadata(file))
        return key

    def upload_bytes(self, file_bytes: bytes, filename: str, content_type: str):
        key = f"{self.agent_id}/{filename}"
        self.s3_manager.upload_file(file_bytes, key, {
            "filename": filename,
            "content_type": content_type,
            "size": str(len(file_bytes)),
            "agent_id": self.agent_id
        })
        return key
    
    def delete_file(self, key: str):
        return self.s3_manager.delete_file(key)
    
    def list_files(self):
        return self.s3_manager.list_files(self.agent_id)
    