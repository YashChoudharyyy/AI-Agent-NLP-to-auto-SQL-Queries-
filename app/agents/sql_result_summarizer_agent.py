from app.agents.base_agent import BaseAgent
import json
from openai.types.chat import ChatCompletion

class SQLResultSummarizerAgent(BaseAgent):
    """
    Agent that summarizes SQL query results using an LLM.
    """
    def __init__(self, client):
        """
        Initializes the SQLResultSummarizerAgent with an OpenAI client.
        Args:
            client: The OpenAI client instance.
        """
        self.client = client

    def can_handle(self, message: str) -> bool:
        """
        Determines if this agent can handle the message. Always returns False (explicit use only).
        Args:
            message (str): The user message.
        Returns:
            bool: Always False.
        """
        return False  # This agent is always called explicitly

    def handle(self, message: str) -> str:
        """
        Required to satisfy BaseAgent, but not used. Returns a usage message.
        Args:
            message (str): The user message.
        Returns:
            str: Usage message.
        """
        return "This agent must be called using handle_result(results, original_question)"

    def handle_result(self, results: list, original_question: str = None, model: str = "gpt-4", model_id: str = None, extra: dict = None) -> str:
        prompt = (
            "You are a data analyst. Summarize the SQL query results below in simple terms.\n"
            "If possible, highlight key trends, values, or outliers.\n"
            f"\nQUERY RESULTS:\n{json.dumps(results[:50], indent=2)}\n"
        )
        if original_question:
            prompt += f"\nOriginal user question: {original_question}\n"

        model_to_use = model_id if model_id else model
        extra = extra or {}
        response = self.client.chat.completions.create(
            model=model_to_use,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=400,
            **extra
        )
        return response.choices[0].message.content.strip()
