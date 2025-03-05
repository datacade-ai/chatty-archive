from beanie import Document
from pydantic import BaseModel
from typing import Optional, List

class Agent(Document):
    name: str
    description: str
    organization: str
    personality: str  # e.g., "friendly and helpful", "analytical and precise"
    goals: List[str] = []  # e.g., ["Help users find information", "Explain complex topics simply"]
    constraints: List[str] = []  # e.g., ["Never provide financial advice", "Always be respectful"]
    custom_prompt: Optional[str] = None  # Optional override for the entire prompt
    
    class Settings:
        name = "agents"
    
    def generate_prompt(self) -> str:
        """Generate a prompt for this agent based on its attributes."""
        if self.custom_prompt:
            return self.custom_prompt
            
        prompt_parts = [
            f"You are {self.name}, an AI assistant for {self.organization} with the following traits:",
            f"Description: {self.description}",
            f"Personality: {self.personality}",
        ]
        
        if self.goals:
            goals_text = "\n- ".join([""] + self.goals)
            prompt_parts.append(f"Your goals are:{goals_text}")
            
        if self.constraints:
            constraints_text = "\n- ".join([""] + self.constraints)
            prompt_parts.append(f"Your constraints are:{constraints_text}")
            
        return "\n\n".join(prompt_parts)
    
class AgentCreate(BaseModel):
    name: str
    description: str
    personality: str
    goals: list[str] = []
    constraints: list[str] = []
    custom_prompt: str = None
