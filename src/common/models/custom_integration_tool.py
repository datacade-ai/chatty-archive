from src.common.model import SupabaseModel
from typing import Dict, Optional
from src.modules.custom_integration.pydantic_models.custom_app_create import IntegrationCreate
import logfire
from fastapi_cache.decorator import cache
from src.common.cache_invalidation import generic_key_builder, CustomCoder
class CustomIntegrationTool(SupabaseModel):
    __table__ = 'custom_integration_tool'
    type: str
    name: str
    description: str
    parameters: Dict
    headers: Dict
    api: str
    request_type: str
    custom_integration_id: int
    metadata: Optional[Dict] = None
    is_active: bool = True
    docstring:Optional[str] = None
    expected_output:Optional[Dict] = None

    @classmethod
    def save_tool(cls, tool_data: IntegrationCreate):
        """
        Create a new custom integration tool from the provided data
        
        Args:
            tool_data: Validated tool data from CustomIntegrationToolCreate
        
        Returns:
            CustomIntegrationTool: The created tool instance
        """
        logfire.info(f"Creating new custom integration tool: {tool_data.name}")
        
        tool = cls(
            type=tool_data.type,
            name=tool_data.name,
            description=tool_data.description,
            parameters=tool_data.parameters.dict(),
            headers=tool_data.headers.dict() if tool_data.headers else {},
            api=tool_data.api,
            request_type=tool_data.request_type,
            custom_integration_id=tool_data.custom_integration_id
        )

        tool.save_fields(
            {
                "type": tool.type,
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
                "headers": tool.headers,
                "api": tool.api,
                "request_type": tool.request_type,
                "custom_integration_id": tool.custom_integration_id
            }
        )

        return tool

    @classmethod
    @cache(expire=300,coder=CustomCoder,key_builder=generic_key_builder)
    async def get_active_tools_by_custom_integration_id(cls, custom_integration_id: int):
        tools = cls.find_by(custom_integration_id=custom_integration_id, is_active=True)
        return tools
