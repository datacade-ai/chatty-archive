from typing import List
from pydantic_ai.messages import ModelMessage

def parse(messages_history: List[ModelMessage]) -> dict:
    clean_messages = []
    for message in messages_history:
        for part in message.parts:
            if part.part_kind in ("system-prompt", "tool-call", "tool-return"):
                continue
            clean_messages.append({
                "content":part.content,
                "role":parse_kind(part.part_kind)
            })
    return clean_messages

def parse_kind(kind:str):
    if kind == "user-prompt":
        return "user"
    if kind == "text":
        return "ai"