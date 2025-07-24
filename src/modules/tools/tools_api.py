from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from src.modules.tools.tools_config import AppConnection, App_Mapper, DisconnectApp
from src.modules.tools.nango.nango_rest_service import NangoRestService

router = APIRouter()

@router.api_route("/callback", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"])
async def oauth_callback(request: Request):
    """
    OAuth callback bridge endpoint that redirects to Nango's callback URL
    while preserving all original parameters.
     """
     
    query_params = str(request.url.query) if request.url.query else ""
    

    nango_callback_url = "https://example.invalid"
    if query_params:
        nango_callback_url += f"?{query_params}"
    
    return RedirectResponse(url=nango_callback_url, status_code=308)

@router.post("/connect-app")
async def connect_app(request: AppConnection):

    result = await NangoRestService.get_connection_session_token(
        agent_id=request.agent_id,
        organization_id=request.organization_id,
        allowed_integration=App_Mapper[request.app_name]
    )

    return result


@router.post("/disconnect-app")
async def disconnect_app(request: DisconnectApp):

    result = await NangoRestService.remove_connection(
        connection_id=request.connection_id,
        provider_config_key=App_Mapper[request.app_name]
    )

    return result


