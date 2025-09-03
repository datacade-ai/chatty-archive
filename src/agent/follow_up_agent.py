from src.agent.utils import get_parsed_messages, parse
from src.agent.base.prompts import FOLLOW_UP_MESSAGE_PROMPT
from src.agent.base.impl.main_agent_impl import clean_response
from pydantic_ai import Agent
from src.agent.utils import parse

async def get_follow_up_message_for_conversation(conversation_id:str):
    parsed_messages = await get_parsed_messages(conversation_id)
    filtered_messages = parse(parsed_messages)
    conversation_string = "\n".join([f"{m.get('role')}: {m.get('content')}" for m in filtered_messages])

    agent = Agent(
        model="google-gla:gemini-2.5-flash",
        system_prompt=FOLLOW_UP_MESSAGE_PROMPT,
    )

    user_prompt = f"""
        Write one cohesive follow-up message that feels personal to the user’s last input and subtly indicates that the conversation will be closed if they do not reply.

        Here is the conversation:
        {conversation_string}
    """

    result = await agent.run(user_prompt)

    parsed_last_message = parse(result.all_messages())[-1:]

    parsed_response = await clean_response(parsed_last_message)

    return parsed_response[0].get("content")