from enum import Enum

from octostar.utils.jobs.apps import get_app_secret

MAX_CHUNK_LENGTH = 4000
MAX_TOKENS_PER_PROMPT = 32000
SAFE_TOKENS_MARGIN = 0.05
OPENAI_TOKEN = get_app_secret.sync("OPENAI_TOKEN")
OPENAI_MODEL = "gpt-4-turbo"

class MessageType(Enum):
    BASE_INSTRUCTIONS = 0
    GENERAL_CONTEXT = 1
    USER_QUESTION = 2
    USER_ENTITIES = 3
    TASK_INSTRUCTIONS = 4
    CHATBOT_RESPONSE = 5
    CHATBOT_EXPLANATION = 6
    CHATBOT_PROPOSALS = 7
    ERROR = 8