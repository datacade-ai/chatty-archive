from fastapi import APIRouter
from src.modules.tools.tools_config import AppConnection, App_Mapper
from src.modules.tools.nango.nango_rest_service import NangoRestService

router = APIRouter()

@router.post("/connect-app")
async def connect_app(request: AppConnection):

    result = await NangoRestService.get_connection_session_token(
        agent_id=request.agent_id,
        organization_id=request.organization_id,
        allowed_integration=App_Mapper[request.app_name]
    )

    return result

