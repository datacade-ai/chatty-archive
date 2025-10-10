from src.modules.tools.nango.nango_rest_service import NangoRestService
from src.modules.tools.tools_config import TOOLS_MAPPER, App_Mapper
from src.common.models.custom_integration_tool import CustomIntegrationTool
from src.common.models.external_integration import Integration
from typing import List,Type,Any
from pydantic import BaseModel,create_model,Field, BeforeValidator
from pydantic_ai import Tool
from pydantic_ai import ModelRetry
from aiohttp import ClientSession
from src.agent.base.base_agent import Agent
import logfire
from typing import Optional, Annotated
import json

def _coerce_to_string(value):
    if value is None or value == "" or isinstance(value,str):
        return value
    
    try:
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False)
        return str(value)
    except Exception:
        return str(value)

class ToolResult(BaseModel):
    result:Any

class ToolAgentFactory:
    def __init__(self,tools:List[Tool],metadata:dict={}):
        self.tools = tools
        self.metadata = metadata
    
    def get_agent_with_tools(self,*args,**kwargs):
        return Agent(
            tools=self.tools,
            *args,
            **kwargs
        )

    @classmethod
    async def create_for_custom_integrations(cls,app_id: int,metadata:dict={}):
        tools = await CustomIntegrationTool.get_active_tools_by_custom_integration_id(app_id)
        tools = [cls.get_tool_callable(tool,metadata) for tool in tools]
        return cls(tools,metadata)

    @classmethod 
    async def get_tool_params_for_protected_tools(cls,integration: Integration, app_name:str,thread_id:str):
        if not integration.oauth_external_id:
            raise Exception("OAuth external ID is not set for this integration")

        creds = await NangoRestService.get_connection_info(integration.oauth_external_id,App_Mapper[app_name])
        auth_type = creds.get("credentials",{}).get("type")
        app = creds.get("provider_config_key","")
        tool_params = None
     
        if auth_type == "API_KEY" or auth_type == "BASIC":
            domain = creds.get("connection_config", {}).get("subdomain", "")
            api_key = creds.get("credentials", {}).get("apiKey", "") or creds.get("credentials", {}).get("username", "")
            tool_params = (domain, api_key)

        elif auth_type == "OAUTH2" and app != "zendesk":
            access_token = creds.get("credentials", {}).get("access_token", "")
            tool_params = (access_token,)

        elif auth_type == "OAUTH2" and app == "zendesk":
            access_token = creds.get("credentials", {}).get("access_token", "")
            subdomain = creds.get("connection_config", {}).get("subdomain", "")
            tool_params = (subdomain,access_token,thread_id)

        return tool_params

    @classmethod
    async def create_for_external_integrations(cls,entity_id: str,task:str,app_name:str,thread_id:str,external_metadata:dict={}):
        tools = []
        integration = await Integration.get_app_integration_tools_by_app_name(entity_id,app_name)
        tool_params = None
        
        metadata = integration.metadata or {}
        if metadata.get("public_tools",False) == True:
            tool_params = {"shopify_domain":external_metadata.get("shopify_domain",None)} if external_metadata.get("shopify_domain",None) else metadata.get("tool_params",None)
            if not tool_params:
                raise Exception("Tool params are not set for this integration")
            tool_params = tuple(tool_params.values())
        else:
            tool_params = await cls.get_tool_params_for_protected_tools(integration,app_name,thread_id)

        tool_metadata_by_name = {}

        for eit in integration.external_integration_tool:
            for tool_name in eit.external_action.tools_needed:
                if tool_name not in tool_metadata_by_name or not tool_metadata_by_name[tool_name]:
                    tool_metadata_by_name[tool_name] = getattr(eit, "metadata", None)

        if tool_params:
            for tool_name, tool_metadata in tool_metadata_by_name.items():
                if tool_name in TOOLS_MAPPER:
                    tool_func = TOOLS_MAPPER[tool_name]
                    try:
                        tool = tool_func(*tool_params, tool_metadata) if tool_metadata else tool_func(*tool_params)
                    except TypeError:
                        tool = tool_func(*tool_params)
                    tools.append(tool)
        
        return cls(tools)
    
    @classmethod
    def get_tool_callable(cls,tool:CustomIntegrationTool,metadata:dict={}):
        model:Type[BaseModel] = cls.create_custom_tool_input_model(
            tool.parameters,
            tool.name,
            strict=True
            )
        metadata_model = metadata_model_from_tool(tool)
        response_model = cls.create_custom_tool_input_model(tool.expected_output,name=f"{tool.name}_response_model") if tool.expected_output else None
        if metadata_model is None:
            metadata_model = create_model("Metadata",**{})

        async def func(data:model,metadata:metadata_model): # type: ignore
            logfire.info(f"Data json schema: {data.model_json_schema()}")
            data = data.model_dump(
                by_alias=True
            )
            metadata = metadata.model_dump()
            logfire.info(f"Data: {data}")
            if data.get("items") is not None:
                data = data.get("items")
            request_type = tool.request_type
            
            try:
                url = tool.api.format(**metadata)

                headers = tool.headers
                for key,value in headers.items():
                    headers[key] = value.format(**metadata)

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
                logfire.info(f"URL: {url}")
                logfire.info(f"Data: {data}")
            async with ClientSession() as session:
                async with session.request(request_type, url, headers=headers, **data) as response:
                    if 200 <= response.status < 300:
                        response_text = await response.text()
                    else:
                        return await response.text()
            if response_model:
                validated = response_model.model_validate_json(response_text)
                return ToolResult(
                    result=validated.model_dump_json()
                )
            else:
                return ToolResult(
                    result=response_text
                )

        return Tool(
            func,
            description=tool.docstring,
            name=tool.name,
            max_retries=3,
            docstring_format="google"
        )
    
    @classmethod
    def create_custom_tool_input_model(cls,schema:dict,name="embedded_model",**kwargs):
        schema_type = schema.get("type")
        strict = kwargs.get("strict",False)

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

                inner_model = cls.create_custom_tool_input_model(value,name=name+"_inner_model",**extra_values,**kwargs)
                fields[key] = inner_model if isinstance(inner_model, tuple) else (inner_model, Field(description=value.get("description")))
            
            doc = schema.get("description","")
            return create_model(name,**fields, __doc__= doc )

        elif schema_type == 'array':
            items = schema.get("items")

            if items.get("type") == "object":
                model = cls.create_custom_tool_input_model(items,name=name+"_inner_model",**kwargs)
            elif items.get("type") == "string":
                str_type = Annotated[Optional[str], BeforeValidator(_coerce_to_string)] if not strict else str
                model = str_type
            elif items.get("type") == "number":
                model = float
            elif items.get("type") == "integer":
                model = int
            elif items.get("type") == "boolean":
                model = bool
            elif items.get("type") == "array":
                model = cls.create_custom_tool_input_model(items,**kwargs)
            else:
                model = Any

            return (List[model], Field(default_factory=list,description=items.get("description")))

        elif schema_type == 'number':
            return (
                Optional[float] if not strict else float,
                Field(description=schema.get("description"),default=None if not strict else ...)
            )
        elif schema_type == 'integer':
            return (
                Optional[int] if not strict else int,
                Field(description=schema.get("description"),default=None if not strict else ...)
            )
        elif schema_type == 'string':
            str_type = Annotated[Optional[str], BeforeValidator(_coerce_to_string)] if not strict else str
            return (
                str_type,
                Field(description=schema.get("description"),default=None if not strict else ...)
            )
        elif schema_type == 'boolean':
            return (
                Optional[bool] if not strict else bool,
                Field(description=schema.get("description"),default=None if not strict else ...)
            )
        elif schema_type == 'null':
            return (
                Optional[type(None)] if not strict else type(None),
                Field(description=schema.get("description"),default=None if not strict else ...)
            )
        elif schema_type is None:
            return create_model("Empty", **{})
    
    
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
