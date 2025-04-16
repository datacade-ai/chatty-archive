from pydantic import BaseModel, Field

class IntegrationCreate(BaseModel):
    app_name: str = Field(
        description="Name of the application",
        examples=["Gmail", "Google Calendar"]
    )
    agent_id: str = Field(
        description="Unique identifier for the agent",
        examples=["agent_123", "user_456"]
    )

    class Config:
        json_schema_extra = {
            "example": {
                "app_name": "Gmail",
                "agent_id": "REDACTED"
            }
        }
