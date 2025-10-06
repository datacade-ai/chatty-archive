from pydantic import BaseModel

class GetGoogleSheets(BaseModel):
    agent_id: str

class GetGoogleSheetsSheetNames(BaseModel):
    agent_id: str
    spreadsheet_id: str

class GetGoogleSheetsHeaderRow(BaseModel):
    agent_id: str
    spreadsheet_id: str
    sheet_name: str

class DeleteCache(BaseModel):
    agent_id: str
    app_name: str