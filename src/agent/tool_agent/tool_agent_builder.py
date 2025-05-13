from src.common.models.custom_integration_tool import CustomIntegrationTool
from src.modules.composio.composio_config import AppConfig
from typing import List,Type
from pydantic import BaseModel,create_model,Field
from pydantic_ai import Tool
from composio_langchain import ComposioToolSet
from composio.client.enums.action import Action
from pydantic_ai import Agent, ModelRetry
from aiohttp import ClientSession

class ToolResult(BaseModel):
    result:str

class ToolAgentBuilder:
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
        tools = CustomIntegrationTool.get_tools_by_custom_integration_id(app_id)
        tools = [cls.get_tool_callable(tool,metadata) for tool in tools]
        return cls(tools)
    
    @classmethod
    async def create_for_composio_integrations(cls,entity_id: int,task:str,app_name:str):
        composio_toolset = ComposioToolSet()
        tools = composio_toolset.get_tools(actions=AppConfig.INTEGRATION_ACTIONS.get(app_name), entity_id=entity_id)
        tools = [cls.get_composio_tool_callable(tool,entity_id) for tool in tools]
        return cls(tools)
    
    @classmethod
    def get_tool_callable(cls,tool:CustomIntegrationTool,metadata:dict):
        model:Type[BaseModel] = cls.create_custom_tool_input_model(
            tool.parameters,
            tool.name
            )

        async def func(data:model,reason:str): # type: ignore
            print("-----")

            data = data.model_dump(
                by_alias=True
            )
            merged_data = {**data, **metadata}
            
            if data.get("items"):
                data = data.get("items")
            

            print(reason)
            print(data)
            print(type(data))

            request_type = tool.request_type
            
            try:
                url = tool.api.format(**merged_data)
                print("url->",url)
                headers = tool.headers
                for key,value in metadata.items():
                    headers[key] = value.format(**merged_data)
            except KeyError as e:
                raise ModelRetry(
                    f"{e} is missing please ask the user for it and try again"
                )

            if request_type.lower() in ['get','delete']:
                data = {
                    "params": data
                }
            else:
                data = {
                    "json": data
                }
            print("data->",data)
            async with ClientSession() as session:
                async with session.request(request_type, url, headers=headers, **data) as response:
                    response_text = await response.text()

            print(response_text)
            print(metadata)
            print("-----")

            return ToolResult(
                result=response_text
            )

        return Tool(
            func,
            description=tool.description,
            name=tool.name
        )
    
    @classmethod
    def create_custom_tool_input_model(cls,schema:dict,name="",**kwargs):
        
        schema_type = schema.get("type")
        

        if schema_type == 'object':
            fields = {}
            extra_values = {}

            properties = schema.get("properties")
            
            for key,value in properties.items():
                if key.startswith("_"):
                    extra_values = {
                        "serialization_alias":key
                    }
                    key = key[1:]

                fields[key] = cls.create_custom_tool_input_model(value,**extra_values)
            return create_model(name,**fields)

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
    
    @classmethod
    def get_composio_tool_callable(cls,tool,entity_id:str):
        model:Type[BaseModel] = tool.args_schema

        def func(data:model,reason:str): # type: ignore
            composio_toolset = ComposioToolSet()
            action_enum = getattr(Action, tool.name)

            print("action_enum->",action_enum)
            print("data->",data)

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
            name=tool.name
        )
