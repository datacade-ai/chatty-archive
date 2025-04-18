from fastapi import APIRouter
from src.common.models.custom_integration_tool import CustomIntegrationTool
from src.modules.custom_integration.pydantic_models.custom_app_create import IntegrationCreate
from src.modules.custom_integration.pydantic_models.custom_tool_create import CustomIntegrationToolCreate
from src.common.models.composio_integration import Integration, IntegrationType

router = APIRouter()

@router.post("/integration")
async def create_custom_app(app_data: IntegrationCreate):
    """
    Create a new custom app integration with its associated tools.
    """

    integration = Integration.save_integration(
        agent_id=app_data.agent_id,
        apps=app_data.app_name,
        type=IntegrationType.CUSTOM
    )

    return integration

@router.post("/custom-integration-tool")
async def create_custom_integration_tool(tool: CustomIntegrationToolCreate):
    
    db_tool = CustomIntegrationTool(
        type=tool.type,
        name=tool.name,
        description=tool.description,
        parameters=tool.parameters.dict(),
        headers=tool.headers.dict() if tool.headers else {},
        api=tool.api,
        request_type=tool.request_type,
        custom_integration_id=tool.custom_integration_id
    )

    db_tool.save()

    return  { "message": "Tool created successfully" }
