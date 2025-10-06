from datetime import datetime
from src.common.models.external_integration import Integration
from src.agent.base.prompts import get_kwargs_async
from src.settings import settings
from src.common.models.external_integration import IntegrationType
from jinja2 import Template

def format_tool_parameters(tools: list):
    formatted_tools = []
    tool_metadata = {}
    is_array_wrapped = False

    for tool in tools:
        parameters = tool.parameters

        if parameters.get("type") == "array":
            parameters = {
                "type": "object",
                "properties": {
                    "items": {
                        "type": "array",
                        "items": parameters.get("items", {})
                    }
                }
            }

        if not parameters:
            parameters = {"type": "object", "properties": {}}

        formatted_tool = {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": parameters
            }
        }

        if hasattr(tool, 'metadata') and tool.metadata:
            is_array_wrapped = tool.metadata.get("arrayWrap", False)
            
        tool_metadata[tool.name] = {
            "api": tool.api,
            "headers": tool.headers,
            "request_type": tool.request_type,
            "isArrayWrapped": parameters.get("type") == "array" or is_array_wrapped
        }

        formatted_tools.append(formatted_tool)

    return formatted_tools, tool_metadata

async def get_system_prompt(app_name: str, app_id: str,app_type:str,metadata:dict={}):
    model_kwargs = await get_kwargs_async("Tool Agent", label=settings.ENVIRONMENT)
    system_prompt = model_kwargs.get("system_prompt")

    if app_type == IntegrationType.EXTERNAL.value:
        
        guidelines = await get_kwargs_async(app_name,label=settings.ENVIRONMENT)
        template = Template(guidelines.get("system_prompt"),trim_blocks=True,lstrip_blocks=True)
        guidelines = template.render(
            tool_list=metadata.get("available_tools")
        )
    else:
        integration = await Integration.get_app_integration_by_id(app_id)
        guidelines = integration.description

    formatted_prompt = system_prompt.format(
        date_time=datetime.now().strftime("%Y-%m-%d %H:%M"),
        guidelines=guidelines,
        metadata=metadata
    )

    return {
        "system_prompt": formatted_prompt,
        "model": model_kwargs.get("model")
    }
