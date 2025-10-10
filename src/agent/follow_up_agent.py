from src.agent.utils import get_parsed_messages, parse
from src.agent.base.prompts import FOLLOW_UP_MESSAGE_PROMPT
from pydantic_ai import Agent
from pydantic_ai import RunContext
from typing import Any
from pydantic_ai.exceptions import ModelRetry
from src.agent.base.factories.main_agent_factory import clean_fallabck_models
from src.agent.base.prompts import clean_response_prompt

async def get_follow_up_message_for_conversation(conversation_id:str):
    try:
        parsed_messages = await get_parsed_messages(conversation_id)
        filtered_messages = parse(parsed_messages)
        conversation_string = "\n".join([f"{m.get('role')}: {m.get('content')}" for m in filtered_messages])
    except Exception as _:
        conversation_string = "user: Hello."

    agent = get_agent()

    user_prompt = f"""
        Write one cohesive follow-up message that feels personal to the user’s last input and subtly indicates that the conversation will be closed if they do not reply.

        Here is the conversation:
        {conversation_string}
    """

    result = await agent.run(user_prompt)

    parsed_last_message = parse(result.all_messages())[-1:]

    return parsed_last_message[0].get("content")


def get_agent():
    agent = Agent(
        model="google-gla:gemini-2.5-flash",
        system_prompt=FOLLOW_UP_MESSAGE_PROMPT,
    )

    @agent.output_validator
    async def output_validator(ctx:RunContext[Any],output:Any) -> bool:
        print("==============================")
        print("output",output)
        print("==============================")
        if isinstance(output,str) and output != "":
            cleaner_agent = Agent(
                model=clean_fallabck_models(),
                system_prompt=clean_response_prompt
            )
            prompt_cleaning = f"""Here is the outgoing message that you have to inspect:
            
            <outgoing_message>
            {output}
            </outgoing_message>
            """
            cleaned_agent_response = await cleaner_agent.run(prompt_cleaning)
        elif output == "":
            raise ModelRetry(
                "You gave an empty response. Please give a proper response. Do not apoligize or repeat just continue the conversation."
            )
        else:
            return output

        return cleaned_agent_response.output
    return agent