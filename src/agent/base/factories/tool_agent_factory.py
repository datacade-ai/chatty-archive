from src.common.models.custom_integration_tool import CustomIntegrationTool
from src.common.models.composio_integration import Integration
from src.modules.composio.custom_tools.shopify import ShopifyTools
from src.agent.utils import get_connection_info
from typing import List,Type
from pydantic import BaseModel,create_model,Field
from pydantic_ai import Tool
from composio_langchain import ComposioToolSet
from composio.client.enums.action import Action
from pydantic_ai import ModelRetry
from aiohttp import ClientSession
from src.agent.base.base_agent import Agent

class ToolResult(BaseModel):
    result:str

class ToolAgentFactory:
    def __init__(self,tools:List[CustomIntegrationTool]):
        self.tools = tools
    
    def get_agent_with_tools(self,*args,**kwargs):
        return Agent(
            tools=self.tools,
            *args,
            **kwargs
        )

    @classmethod
    async def create_for_custom_integrations(cls,app_id: int,metadata:dict={}):
        tools = CustomIntegrationTool.get_active_tools_by_custom_integration_id(app_id)
        tools = [cls.get_tool_callable(tool,metadata) for tool in tools]
        return cls(tools)
    
    @classmethod
    async def create_for_composio_integrations(cls,entity_id: str,task:str,app_name:str):
        composio_toolset = ComposioToolSet()
        tools_needed = set()

        integration = Integration.get_composio_integration_tools_by_app_name(entity_id,app_name)

        for tool in integration.composio_integration_tool:
            tools_needed.update(tool.composio_action.tools_needed)

        creds = await get_connection_info("REDACTED","shopify-testing")

        tools = []
        
        # Create Shopify tools if it's a Shopify integration
        if app_name.lower() == "shopify":

            print("creds->",creds)

            domain = creds.get("connection_config", {}).get("subdomain", "")
            api_key = creds.get("credentials", {}).get("apiKey", "")
            
            # Mapping of tool names to their corresponding static methods
            shopify_tool_mapping = {
                "find_products_by_title": ShopifyTools.get_find_products_by_title,
                "find_products_by_id": ShopifyTools.get_find_products_by_id,
                "find_order_by_id": ShopifyTools.get_find_order_by_id,
                "create_shopify_customer": ShopifyTools.get_create_shopify_customer,
                "find_customer_by_identifier": ShopifyTools.get_find_customer_by_identifier,
                "create_shopify_order": ShopifyTools.get_create_shopify_order,
                "find_order_by_customer": ShopifyTools.get_find_order_by_customer,
            }
            
            # Only create tools that are in tools_needed
            for tool_name in tools_needed:
                if tool_name in shopify_tool_mapping:
                    tool_func = shopify_tool_mapping[tool_name]
                    tool = tool_func(domain, api_key)
                    tools.append(tool)
        
        return cls(tools)
    
    @classmethod
    def get_tool_callable(cls,tool:CustomIntegrationTool,metadata:dict={}):
        model:Type[BaseModel] = cls.create_custom_tool_input_model(
            tool.parameters,
            tool.name
            )
        metadata_model = metadata_model_from_tool(tool)

        if metadata_model is None:
            metadata_model = create_model("Metadata",**{})

        async def func(data:model,metadata:metadata_model): # type: ignore
            data = data.model_dump(
                by_alias=True
            )
            metadata = metadata.model_dump()

            merged_data = {**data, **metadata}
            
            if data.get("items"):
                data = data.get("items")
            request_type = tool.request_type
            
            try:
                url = tool.api.format(**merged_data)
                headers = tool.headers
                for key,value in headers.items():
                    headers[key] = value.format(**merged_data)
            except KeyError as e:
                raise ModelRetry(
                    f"{e} is missing please ask the user for it and try again"
                )

            if request_type.lower() in ['get','delete']:
                for x,y in data.items():
                    if isinstance(y,bool):
                        data[x] = str(y).lower()
                data = {
                    "params": data
                }
            else:
                data = {
                    "json": data
                }
            async with ClientSession() as session:
                async with session.request(request_type, url, headers=headers, **data) as response:
                    response_text = await response.text()

            return ToolResult(
                result=response_text
            )

        return Tool(
            func,
            description=tool.description,
            name=tool.name,
            max_retries=3
        )
    
    @classmethod
    def create_custom_tool_input_model(cls,schema:dict,name="embedded_model",**kwargs):
        schema_type = schema.get("type")

        if schema_type == 'object':
            fields = {}
            extra_values = {}

            properties = schema.get("properties")
            
            for key,value in properties.items():
                extra_values = {}

                if key.startswith("_"):
                    extra_values = {    
                        "serialization_alias":key
                    }
                    key = key[1:]

                fields[key] = cls.create_custom_tool_input_model(value,**extra_values)
            doc = schema.get("description","")
            return create_model(name,**fields, __doc__= doc )

        elif schema_type == 'array':
            items = schema  .get("items")

            if items.get("type") == "object":
                model = cls.create_custom_tool_input_model(items)
            elif items.get("type") == "string":
                model = str
            elif items.get("type") == "number":
                model = int
            
            return (List[model],Field(default_factory=list))

        elif schema_type == 'number':
            return (
                int,
                Field(description=schema.get("description"))
            )
        elif schema_type == 'string':
            
            return (
                str,
                Field(description=schema.get("description"),**kwargs)
            )
        elif schema_type == 'boolean':
            return (
                bool,
                Field(description=schema.get("description"),**kwargs)
            )
    
    @classmethod
    def get_composio_tool_callable(cls,tool,entity_id:str):
        model:Type[BaseModel] = tool.args_schema

        def func(data:model,reason:str): # type: ignore
            composio_toolset = ComposioToolSet(entity_id=entity_id)
            action_enum = getattr(Action, tool.name)

            result = composio_toolset.execute_action(
                action=action_enum,
                params=data,
                entity_id=entity_id
            )

            return ToolResult(
                result=str(result)
            )

        return Tool(
            func,
            description=tool.description,
            name=tool.name,
            max_retries=3
        )

def metadata_model_from_tool(tool:CustomIntegrationTool):
    params = []
    
    try:
        tool.api.format(**{})
    except KeyError as e:
        params.append(e.args[0])
    
    headers = tool.headers
    for _,value in headers.items():
        try:
            value.format(**{})
        except KeyError as e:
            params.append(e.args[0])

    if len(params) > 0:
        return create_model(
            "Metadata",
            **{param: (str, Field(description=f"{param} for the user. You must provide this")) for param in params}
        )
    return None
