import json
import re

from sqlalchemy.orm import Session

from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq
from pydantic import ValidationError

from core.config import settings
from core.models import StoryLLMResponse, StoryNodeLLM
from core.prompts import STORY_PROMPT
from models.story import Story, StoryNode

MAX_RETRIES = 3


class StoryGenerator:

    @classmethod
    def get_groq_chain(cls) -> ChatGroq:
        kwargs = {
            "model": "openai/gpt-oss-120b",
            "api_key": settings.GROQ_API_KEY,
        }
        if settings.SERVICE_URL:
            kwargs["base_url"] = settings.SERVICE_URL
        return ChatGroq(**kwargs)

    @classmethod
    def _extract_json(cls, text: str) -> dict | None:
        text = re.sub(r"```(?:json)?\s*", "", text)
        text = re.sub(r"```\s*$", "", text)
        text = text.strip()

        start = text.find("{")
        if start == -1:
            return None

        depth = 0
        in_string = False
        escape = False
        for i in range(start, len(text)):
            c = text[i]
            if escape:
                escape = False
                continue
            if c == "\\":
                escape = True
                continue
            if c == '"':
                in_string = not in_string
                continue
            if in_string:
                continue
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start : i + 1])
                    except json.JSONDecodeError:
                        return None
        return None

    @classmethod
    def generate_story(cls, db: Session, session_id: str, theme: str = "fantasy") -> Story:
        llm = cls.get_groq_chain()

        story_parser = PydanticOutputParser(pydantic_object=StoryLLMResponse)

        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", STORY_PROMPT),
                ("human", "Create the story with this theme: {theme}"),
            ]
        ).partial(format_instructions=story_parser.get_format_instructions())

        messages = prompt.invoke({"theme": theme})
        last_error = None

        for attempt in range(MAX_RETRIES):
            raw_response = llm.invoke(messages)
            response_text = raw_response.content

            try:
                json_data = cls._extract_json(response_text)
                if json_data is None:
                    raise ValueError("No JSON object found in LLM response")

                if "$defs" in json_data or "properties" in json_data:
                    raise ValueError("LLM returned JSON Schema instead of story data")

                story_structure = StoryLLMResponse.model_validate(json_data)
                break
            except (ValueError, ValidationError) as e:
                last_error = e
                if attempt < MAX_RETRIES - 1:
                    continue
                raise ValueError(
                    f"Failed to parse story after {MAX_RETRIES} attempts. Last error: {last_error}"
                ) from last_error

        story_db = Story(title=story_structure.title, session_id=session_id)
        db.add(story_db)
        db.flush()

        cls._process_story_node(db, story_db.id, story_structure.rootNode, is_root=True)
        db.commit()
        return story_db

    @classmethod
    def _process_story_node(
        cls, db: Session, story_id: int, node_data: StoryNodeLLM, is_root: bool = False
    ) -> StoryNode:
        node = StoryNode(
            story_id=story_id,
            content=node_data.content,
            is_root=is_root,
            is_ending=node_data.isEnding,
            is_winning_ending=node_data.isWinningEnding,
            options=[],
        )
        db.add(node)
        db.flush()

        if not node.is_ending and node_data.options:
            options_list = []
            for option_data in node_data.options:
                if not option_data.nextNode:
                    continue
                child_node = cls._process_story_node(db, story_id, option_data.nextNode, False)
                options_list.append({"text": option_data.text, "node_id": child_node.id})
            node.options = options_list

        db.flush()
        return node
