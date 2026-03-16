from app.agents.base_agent import BaseAgent
from app.db.DB_Agent import DatabaseAgent
from app.utils.llm_client import get_llm_client

class GPTAgent(BaseAgent):
    """
    Agent that decides whether to route a message to the database agent or handle it as a general assistant (GPT).
    """
    def __init__(self, client, db_agent: DatabaseAgent):
        """
        Initializes the GPTAgent with an OpenAI client and a database agent.
        Args:
            client: The OpenAI client instance.
            db_agent (DatabaseAgent): The database agent to route SQL queries to.
        """
        self.client = client
        self.db_agent = db_agent

    def can_handle(self, message: str) -> bool:
        """
        Determines if this agent can handle the message. Always returns True.
        Args:
            message (str): The user message.
        Returns:
            bool: Always True.
        """
        return True  # Always handles and decides internally

    def handle(self, message: str, db_id: str = "", **kwargs) -> str:
        """
        Handles the message by deciding whether to route to the DB agent or respond as GPT.
        Args:
            message (str): The user message.
            db_id (str, optional): The database identifier.
            **kwargs: Additional context (context_summary, chat_id, filtered_schema).
        Returns:
            str: The agent's response.
        """
        context_summary = kwargs.get("context_summary", "").strip()
        chat_id = kwargs.get("chat_id", "")
        filtered_schema = kwargs.get("filtered_schema", None)
        model = kwargs.get("model", "gpt-4")

        # Routing prompt as before...
        routing_prompt = f"""
You are a smart routing assistant.

Your job is to decide whether the user's latest message should be sent to the database agent (SQL)
or to a general assistant (GPT). Use the conversation summary and message content.

Route to SQL agent ONLY if the user is asking for specific data, metrics, or insights from the database.
Route to GPT agent for general questions, report generation requests, explanations, or creative tasks.

Reply only with one word: "sql" or "gpt"

Examples:
- Message: "Generate a report on animals" → gpt
- Message: "Create a summary about animal data" → gpt
- Message: "Generate a report on animal using JSON array" → gpt
- Message: "what's the highest revenue in hoopla?" → sql
- Message: "show me animal data from the database" → sql
- Message: "what are the top 10 animal series?" → sql
- Message: "and what about Plex?" → sql
- Message: "what is Plex?" → gpt
- Message: "hi there!" → gpt
- Message: "give me insights from google play store" → sql
- Message: "what did you just tell me?" → gpt
- Message: "what is my name?" → gpt
- Message: "tell me about myself" → gpt

--- Conversation summary ---
{context_summary}

--- User message ---
{message}
"""

        try:
            client, model_id, extra = get_llm_client(model)
            decision_response = client.chat.completions.create(
                model=model_id,
                messages=[{"role": "user", "content": routing_prompt.strip()}],
                max_tokens=1,
                temperature=0.0,
                **extra
            )
            decision = decision_response.choices[0].message.content.strip().lower()
            # Robust: treat anything not 'sql' as 'gpt'
            if decision != "sql":
                decision = "gpt"
            print(f"[GPTAgent] Routing decision: {decision}")
            if decision == "sql":
                return self.db_agent.handle(
                    message,
                    db_id,
                    filtered_schema=filtered_schema,
                    context_summary=context_summary,
                    model=model
                )
        except Exception as e:
            print(f"[GPTAgent] Routing fallback due to error: {e}")

        # Always use the selected model for the GPT response
        system_prompt = (
            "You are a helpful assistant powered by 1ViewBusiness.\n"
            "Stay in context of the user prompt and conversation summary only.\n"
            "Respond in clear, newline-separated sentences without special formatting."
        )
        if context_summary:
            system_prompt += f"\n\nConversation so far:\n{context_summary}"

        client, model_id, extra = get_llm_client(model)
        response = client.chat.completions.create(
            model=model_id,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": message}
            ],
            max_tokens=1000,
            temperature=0.7,
            **extra
        )
        return response.choices[0].message.content.strip()
