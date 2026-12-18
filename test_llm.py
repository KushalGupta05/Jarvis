"""Manual local integration check. No action is approved or executed."""

from core.config import load_config
from core.llm import LLMBrain
from memory.conversation import ConversationMemory
from tools import ToolRouter


def main():
    config = load_config()
    model = LLMBrain(config["llm"]["model"], config["llm"]["fallback_model"])
    tools = ToolRouter(ConversationMemory()).tools
    print(f"Testing {model.model} against the local Ollama server…")
    proposal = model.generate_response("Open Chrome", tools, "", config["user"])
    print("Proposed response", proposal)


if __name__ == "__main__":
    main()
