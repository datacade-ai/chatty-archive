from pydantic import BaseModel, Field
from typing import Dict, List, Optional

class ParameterProperty(BaseModel):
    type: str
    description: str

class ParameterSchema(BaseModel):
    type: str = "object"
    properties: Dict[str, ParameterProperty]
    required: List[str]
    additionalProperties: bool = False

class CustomIntegrationToolCreate(BaseModel):
    type: str = Field(
        default="function",
        description="Type of the integration tool"
    )
    name: str = Field(
        description="Name of the tool function"
    )
    description: str = Field(
        description="Description of what the tool does"
    )
    parameters: ParameterSchema = Field(
        description="Schema defining the parameters for the tool"
    )
    headers: Optional[ParameterSchema] = Field(
        default=None,
        description="Schema defining the headers for the tool"
    )
    api: str = Field(
        description="API endpoint URL"
    )
    request_type: str = Field(
        description="HTTP method (GET, POST, etc.)"
    )
    custom_integration_id: int = Field(
        description="ID of the custom integration this tool belongs to"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "type": "function",
                "name": "send_email",
                "description": "Send an email to a given recipient with a subject and message.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "to": {
                            "type": "string",
                            "description": "The recipient email address."
                        },
                        "subject": {
                            "type": "string",
                            "description": "Email subject line."
                        },
                        "body": {
                            "type": "string",
                            "description": "Body of the email message."
                        }
                    },
                    "required": ["to", "subject", "body"],
                    "additionalProperties": False
                },
                "headers": {
                    "type": "object",
                    "properties": {
                        "Authorization": {
                            "type": "string",
                            "description": "Bearer token for authentication"
                        }
                    },
                    "required": ["Authorization"],
                    "additionalProperties": False
                },
                "api": "https://example.invalid",
                "request_type": "POST",
                "custom_integration_id": 1
            }
        }