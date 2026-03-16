from app.agents.base_agent import BaseAgent

class TableSelectorAgent(BaseAgent):
    """
    Agent that selects the most relevant tables from a schema based on a user question.
    """
    def __init__(self, client, schema):
        """
        Initializes the TableSelectorAgent with an OpenAI client and schema.
        Filters out temp, backup, deprecated, and consolidated tables by default.
        Args:
            client: The OpenAI client instance.
            schema (list): List of table dicts.
        """
        self.client = client

        # ✅ Filter schema: exclude temp, backup, deprecated, etc.
        self.schema = [
            t for t in schema
            if not any(
                kw in t["table"].lower()
                for kw in ["temp", "consolidated", "deprecated", "backup"]
            )
        ]

    def can_handle(self, message: str) -> bool:
        """
        Determines if this agent can handle the message. Always returns True.
        Args:
            message (str): The user message.
        Returns:
            bool: Always True.
        """
        return True

    def handle(self, message: str) -> list:
        """
        Selects the most relevant tables for the user question using LLM and strict rules.
        Args:
            message (str): The user question.
        Returns:
            list: List of selected table dicts.
        """
        table_descriptions = "\n".join(
            f"- {t['table']}: {t.get('description', '').strip()}"
            for t in self.schema
        )

        prompt = (
            "You are a helpful assistant. Your task is to select the most relevant table names "
            "based on the user question. Below is a list of tables and their descriptions.\n\n"

            "🚫 STRICT RULES:\n"
            "- Do NOT select tables with names like temp, backup, consolidated, or deprecated unless the question explicitly mentions them.\n"
            "- Only pick multiple tables if the question uses words like 'compare', 'difference', 'vs', 'union', 'all', or names more than one brand.\n"
            "- Otherwise, return only a single most relevant table.\n"
            "- Treat aliases in descriptions as valid matches. For example, if a table lists alias 'hoopla', match it for 'hoopla' queries.\n"
            "- Do NOT assume that a keyword like 'plex' refers to a column filter — it only helps identify the table.\n"
            "- Selecting a table does NOT mean a WHERE clause should be used later.\n"
            "- Be strict. Do NOT assume. Only select tables that clearly match the question.\n\n"

            f"TABLES:\n{table_descriptions}\n\n"
            f"QUESTION:\n{message}\n\n"
            "RELEVANT TABLES (comma-separated table names only):"
        )

        response = self.client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=100,
        )

        raw_output = response.choices[0].message.content.strip()
        print("[TableSelectorAgent] Raw model output:", raw_output)

        # 🛡 Strip formatting like brackets/quotes
        cleaned = raw_output.strip("[]")
        selected_tables = [t.strip().strip("'\"") for t in cleaned.split(",") if t.strip()]

        print("[TableSelectorAgent] Selected tables:", selected_tables)

        # ✅ Return full table entries
        return [t for t in self.schema if t["table"] in selected_tables]
