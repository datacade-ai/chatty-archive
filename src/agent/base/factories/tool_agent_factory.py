from src.modules.tools.nango.nango_rest_service import NangoRestService
from src.modules.tools.tools_config import TOOLS_MAPPER, App_Mapper
from src.common.models.custom_integration_tool import CustomIntegrationTool
from src.common.models.external_integration import Integration
from typing import List,Type
from pydantic import BaseModel,create_model,Field
from pydantic_ai import Tool
from pydantic_ai import ModelRetry
from aiohttp import ClientSession
from src.agent.base.base_agent import Agent
import logfire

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
    async def create_for_external_integrations(cls,entity_id: str,task:str,app_name:str,thread_id:str):
        tools_needed = set()

        integration = Integration.get_app_integration_tools_by_app_name(entity_id,app_name)

        for tool in integration.external_integration_tool:
            tools_needed.update(tool.external_action.tools_needed)

        if not integration.oauth_external_id:
            raise Exception("OAuth external ID is not set for this integration")

        creds = await NangoRestService.get_connection_info(integration.oauth_external_id,App_Mapper[app_name])
        auth_type = creds.get("credentials",{}).get("type")
        app = creds.get("provider_config_key","")
        tools = []
     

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

        if tool_params:
            for tool_name in tools_needed:
                if tool_name in TOOLS_MAPPER:
                    tool_func = TOOLS_MAPPER[tool_name]
                    tool = tool_func(*tool_params)
                    tools.append(tool)
        
        return cls(tools)
    
    @classmethod
    def get_tool_callable(cls,tool:CustomIntegrationTool,metadata:dict={}):
        logfire.info("========Tool creation started=============")
        logfire.info(f"Tool: {tool.model_dump_json(indent=4)}")
        logfire.info(f"Metadata: {metadata}")
        model:Type[BaseModel] = cls.create_custom_tool_input_model(
            tool.parameters,
            tool.name
            )
        metadata_model = metadata_model_from_tool(tool,metadata)

        if metadata_model is None:
            default_metadata = metadata
            metadata_model = create_model("Metadata",**{})
        else:
            default_metadata = None
        logfire.info(f"Metadata model: {metadata_model.model_json_schema()}")
        logfire.info("========Tool created successfully=============")
        async def func(data:model,metadata:metadata_model=default_metadata): # type: ignore
            print("========Calling the tool=============")
            data = data.model_dump(
                by_alias=True
            )
            metadata = metadata.model_dump() if isinstance(metadata,BaseModel) else metadata
            
            print(f"Data: {data}")
            print(f"Metadata: {metadata}")

            if data.get("items"):
                data = data.get("items")
            request_type = tool.request_type
            
            try:
                url = tool.api.format(**metadata)
                print(f"calling url: {url}")
                headers = tool.headers
                for key,value in headers.items():
                    headers[key] = value.format(**metadata)
                print(f"headers: {headers}")
            except KeyError as e:
                raise ModelRetry(
                    f"{e} is missing please ask the user for it and try again"
                )

            if request_type.lower() in ['get','delete']:
                # booleans were not json serializable so we need to convert them to strings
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
        elif schema_type is None:
            return create_model("Empty",**{})
    
def metadata_model_from_tool(tool:CustomIntegrationTool,metadata:dict={}):
    params = []
    
    try:
        tool.api.format(**metadata)
    except KeyError as e:
        params.append(e.args[0])
    
    headers = tool.headers
    for _,value in headers.items():
        try:
            value.format(**metadata)
        except KeyError as e:
            params.append(e.args[0])

    if len(params) > 0:
        logfire.info(f"Params: {params}")
        return create_model(
            "Metadata",
            **{param: (str, Field(description=f"{param} for the user. You must provide this")) for param in params}
        )
    return None
