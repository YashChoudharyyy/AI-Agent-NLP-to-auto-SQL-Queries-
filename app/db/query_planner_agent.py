from app.agents.base_agent import BaseAgent
import tiktoken
import json


class QueryPlannerAgent(BaseAgent):
    """
    Agent that plans SQL queries by generating instructions for SQL generation based on schema and user intent.
    """
    def __init__(self, client):
        """
        Initializes the QueryPlannerAgent with an OpenAI client.
        Args:
            client: The OpenAI client instance.
        """
        self.client = client
        self.token_limit = 12000  # Under 16k model

    def can_handle(self, message: str) -> bool:
        """
        Determines if this agent can handle the message. Always returns False (explicit use only).
        Args:
            message (str): The user message.
        Returns:
            bool: Always False.
        """
        return False

    def _truncate_schema(self, schema_text: str) -> str:
        """
        Truncates the schema text to fit within the token limit for the model.
        Args:
            schema_text (str): The schema as a JSON string.
        Returns:
            str: Truncated schema string.
        """
        try:
            enc = tiktoken.encoding_for_model("gpt-3.5-turbo-16k")
            tokens = enc.encode(schema_text)
            if len(tokens) > self.token_limit:
                print(f"[PlannerAgent] Trimming schema from {len(tokens)} tokens to {self.token_limit}")
                return enc.decode(tokens[:self.token_limit])
            return schema_text
        except Exception as e:
            print(f"[PlannerAgent] Tokenizer fallback: {e}")
            return schema_text[:16000]

    def handle(
        self,
        full_instruction: str,
        schema: list,
        dialect: str = "mssql",
        last_metric: dict | None = None,
        model: str = "gpt-4",
        model_id: str = None,
        extra: dict = None
    ) -> str:
        """
        Generates a single-line SQL planning instruction based on schema, user intent, and context.
        Args:
            full_instruction (str): The user's instruction and context.
            schema (list): The filtered schema.
            dialect (str, optional): SQL dialect (default: mssql).
            last_metric (dict, optional): Last used metric for context.
        Returns:
            str: The SQL planning instruction or error message.
        """
        if not schema:
            return "-- Unable to generate instruction: schema is empty."

        revenue_keywords = ["revenue", "income", "net", "gross", "earning", "profit", "amount"]
        # Add streaming/user metric keywords
        metric_keywords = revenue_keywords + [
            "minutes", "minute", "hours", "hour", "streamed", "users", "streams", "playbacks", "views", "watch", "time"
        ]

        # ✅ Select primary table using message keywords
        message_words = full_instruction.lower().split()
        primary_table = next(
            (t for t in schema if any(w in t.get("table", "").lower() for w in message_words)),
            schema[0]
        )
        table_name = primary_table.get("table")

        def normalize(col):
            return col.lower().replace(' ', '').replace('_', '')

        matching_columns = []
        for col in primary_table.get("columns", []):
            original = col.get("name", "").strip()
            lower = original.lower()
            norm = normalize(original)
            if any(kw in lower or kw in norm for kw in metric_keywords):
                matching_columns.append(original)

        print("[DEBUG] Matching metric columns in primary table:", matching_columns)

        # Find if user asked for 'hours' or 'minutes'
        user_asks_hours = any(kw in [k.lower() for k in metric_keywords] for kw in ["hours", "hour"])
        user_asks_minutes = any(kw in [k.lower() for k in metric_keywords] for kw in ["minutes", "minute"])

        # If no direct match, but user asked for 'hours', look for 'minutes' columns
        if not matching_columns and user_asks_hours:
            for col in primary_table.get("columns", []):
                original = col.get("name", "").strip()
                lower = original.lower()
                norm = normalize(original)
                if "minute" in lower or "minute" in norm:
                    matching_columns.append(original)
            if matching_columns:
                print("[DEBUG] Fallback: using minutes column(s) for hours request:", matching_columns)

        # ✅ Shortcut if exactly one match
        if len(matching_columns) == 1:
            col_name = matching_columns[0]
            if user_asks_hours and ("minute" in col_name.lower()):
                return f"SELECT SUM({col_name}) / 60.0 FROM {table_name}"
            else:
                return f"SELECT SUM({col_name}) FROM {table_name}"

        # 🧠 Build guidance hints
        hints = []
        if matching_columns:
            col_list = "\n".join(f"- {col}" for col in matching_columns)
            hints.append(f"# REVENUE-LIKE COLUMNS IN PRIMARY TABLE:\n{col_list}")
        if last_metric:
            hints.append(
                f"# PREVIOUS METRIC:\nUse `{last_metric['agg']}({last_metric['col']})` "
                f"if the user implies revenue without naming a column."
            )
        if not hints:
            hints.append("# No matching column or context found — planner may respond with a fallback.")

        guidance_hint = "\n\n".join(hints)
        schema_text = self._truncate_schema(json.dumps(schema, indent=2))

        prompt = (
            f"You are a strict SQL query planner for the '{dialect}' dialect.\n"
            f"Your task is to convert the user's instruction into a single SQL generation instruction.\n\n"
            f"RULES:\n"
            f"- Use ONLY tables and columns shown in the SCHEMA.\n"
            f"- NEVER invent column names like 'Partner', 'Platform', etc.\n"
            f"- Only use WHERE clauses if both column AND value are explicitly mentioned.\n"
            f"- If the user refers to total revenue:\n"
            f"   → Prefer SUM() on a matching column.\n"
            f"   → If no match, reuse the PREVIOUS METRIC.\n"
            f"- If neither are available, respond with:\n"
            f"   'User asks for revenue but no column was mentioned'.\n"
            f"- Your response must be ONE line ONLY. No explanation.\n\n"
            f"{guidance_hint}\n\n"
            f"SCHEMA:\n{schema_text}\n\n"
            f"{full_instruction.strip()}\n\n"
            f"INSTRUCTION:"
        )

        try:
            # Use model_id and extra if provided, else fallback
            model_to_use = model_id if model_id else model
            extra = extra or {}
            response = self.client.chat.completions.create(
                model=model_to_use,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=600,
                **extra
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            return f"-- Unable to generate instruction. Error: {str(e)}"
