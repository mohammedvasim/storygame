from typing import List, Optional
from pydantic import BaseModel, Field


class StoryNodeLLM(BaseModel):
    content: str = Field(description="The content of the node")
    isEnding: bool = Field(default=False, description="Whether the node is an ending node")
    isWinningEnding: bool = Field(default=False, description="Whether the node is a winning ending node")
    options: Optional[List["StoryOptionLLM"]] = Field(
        default_factory=list, description="The options of the node"
    )


class StoryOptionLLM(BaseModel):
    text: str = Field(description="The text of the option shown to the user")
    nextNode: Optional[StoryNodeLLM] = Field(description="The next node content and its options")


class StoryLLMResponse(BaseModel):
    title: str = Field(description="The title of the story")
    rootNode: StoryNodeLLM = Field(description="The root node of the story")


StoryNodeLLM.model_rebuild()
