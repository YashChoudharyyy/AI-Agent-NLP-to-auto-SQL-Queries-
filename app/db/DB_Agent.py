from __future__ import annotations
from app.agents.base_agent import BaseAgent
from app.db.schema_fetcher_agent import SchemaFetcherAgent
from app.db.query_planner_agent import QueryPlannerAgent
from app.db.sql_generator_agent import SQLGeneratorAgent
from app.db.table_selector_agent import TableSelectorAgent
from app.db.sql_validator_agent import SQLValidatorAgent
from app.db.sql_executor_agent import SQLExecutorAgent
from app.agents.sql_result_summarizer_agent import SQLResultSummarizerAgent
from app.utils.llm_client import get_llm_client

import re


class DatabaseAgent(BaseAgent):
    """
    Agent that handles database-related queries, including schema fetching, SQL generation, execution, and summarization.
    """
    def __init__(self, client, config: dict):
        """
        Initializes the DatabaseAgent with an OpenAI client and database configuration.
        Args:
            client: The OpenAI client instance.
            config (dict): The database configuration.
        """
        self.client = client
        self.config = config
        self.db_id: str = config.get("id")
        self.dialect: str = config.get("dialect", "mssql").lower()

        self.schema_agent = SchemaFetcherAgent(config)
        self.use_llm_table_selector = True

        self._last_metric: dict | None = None
        self._last_selected_tables: list[str] | None = None

        print(f"[DatabaseAgent] Initialized for database: {config.get('name', 'Unknown')}")

    def can_handle(self, _: str) -> bool:
        """
        Determines if this agent can handle the message. Always returns False (explicit use only).
        Args:
            _ (str): Placeholder for message.
        Returns:
            bool: Always False.
        """
        return False

    def handle(
        self,
        message: str,
        db_id: str,
        filtered_schema: list | None = None,
        context_summary: str = "",
        model: str = "gpt-4"
    ) -> str:
        """
        Handles a user message by generating, validating, executing, and summarizing an SQL query.
        Args:
            message (str): The user message.
            db_id (str): The database identifier.
            filtered_schema (list, optional): Filtered schema for context.
            context_summary (str, optional): Context summary for the agent.
        Returns:
            str: The agent's response, including SQL, summary, and results.
        """
        try:
            print("\n[DatabaseAgent] Handling message:", message)
            full_schema = self.schema_agent.handle(raw=True)
            if isinstance(full_schema, str):
                raise RuntimeError(full_schema)

            # === Only use enabled tables ===
            enabled_tables = [t for t in full_schema if t.get("enabled", True)]
            message_lower = message.lower()
            stopwords = set(['the', 'and', 'for', 'all', 'what', 'is', 'in', 'of', 'to', 'on', 'at', 'by', 'with', 'a', 'an', 'as', 'from', 'db'])
            keywords = [w for w in re.findall(r'\w+', message_lower) if len(w) > 2 and w not in stopwords]
            matched_context = keywords

            def get_names_and_aliases_and_desc(table):
                names = [table["table"].lower()]
                aliases = table.get("aliases", [])
                if isinstance(aliases, str):
                    aliases = [a.strip() for a in aliases.split(",")]
                names.extend(a.lower() for a in aliases if a)
                desc = table.get("description", "").lower()
                return names + [desc]

            enabled_names_and_descs = [item for t in enabled_tables for item in get_names_and_aliases_and_desc(t)]

            # If any keyword matches any enabled table (name, alias, or description), allow. Else, block.
            found_match = False
            for kw in matched_context:
                for name_or_desc in enabled_names_and_descs:
                    if kw in name_or_desc or name_or_desc in kw:
                        found_match = True
                        break
                if found_match:
                    break

            if not found_match:
                return (
                    "Sorry, I don't have access to the table(s) mentioned in your query. "
                    "Please enable the relevant table(s) in the knowledge base."
                )

            # --- STRICT TABLE ACCESS ENFORCEMENT ---
            def get_names_and_aliases(table):
                names = [table["table"].lower()]
                aliases = table.get("aliases", [])
                if isinstance(aliases, str):
                    aliases = [a.strip() for a in aliases.split(",")]
                names.extend(a.lower() for a in aliases if a)
                return names

            enabled_names = [name for t in enabled_tables for name in get_names_and_aliases(t)]

            matched_enabled = set()
            for kw in matched_context:
                for name in enabled_names:
                    if kw in name or name in kw:
                        matched_enabled.add(name)

            allowed_tables = []
            filtered_schema = []
            if matched_enabled:
                filtered_schema = [
                    t for t in enabled_tables
                    if any(
                        kw in t["table"].lower() or any(kw in alias for alias in get_names_and_aliases(t))
                        for kw in matched_context
                    )
                ]
                allowed_tables = [t["table"] for t in filtered_schema]
                self._last_selected_tables = allowed_tables
            else:
                # Only allow explicit table name matching for enabled tables
                schema_tables = [t.get("table") for t in enabled_tables if t.get("table")]
                mentioned_tables = [
                    table for table in schema_tables
                    if table and table.lower() in message_lower
                ]
                if mentioned_tables:
                    print("[DatabaseAgent] Explicit table(s) mentioned:", mentioned_tables)
                    allowed_tables = mentioned_tables
                    filtered_schema = [t for t in enabled_tables if t.get("table") in allowed_tables]
                    self._last_selected_tables = allowed_tables  # Save context
                else:
                    # Use LLM selector only on enabled tables
                    if self.use_llm_table_selector:
                        print("[DatabaseAgent] Selecting tables via LLM (enabled only)...")
                        selector = TableSelectorAgent(self.client, enabled_tables)
                        filtered_schema = selector.handle(message)
                    else:
                        filtered_schema = self.schema_agent._filter_schema(enabled_tables, message)

                    if not filtered_schema:
                        print("[DatabaseAgent] No relevant tables found.")
                        return "No relevant tables found in schema for this query."

                    allowed_tables = []
                    for t in filtered_schema:
                        tbl = t.get("table")
                        if tbl:
                            allowed_tables.append(tbl)
                    self._last_selected_tables = allowed_tables

            # Final check: if no allowed tables, return error
            if not allowed_tables:
                return "No relevant tables found in schema for this query."

            print("[DatabaseAgent] Allowed tables:", allowed_tables)

            table_columns = {}
            for t in filtered_schema:
                tbl = t.get("table")
                if tbl:
                    table_columns[tbl] = [
                        c["name"]
                        for c in t.get("columns", [])
                    ]

            # FINAL SAFETY: Filter allowed_tables and table_columns to only present tables
            enabled_table_set = set(t.get("table") for t in filtered_schema)
            allowed_tables = [t for t in allowed_tables if t in enabled_table_set]
            table_columns = {tbl: cols for tbl, cols in table_columns.items() if tbl in enabled_table_set}

            # Use the correct LLM client/model for all LLM calls
            client, model_id, extra = get_llm_client(model)

            planner = QueryPlannerAgent(client)
            planner_instruction = planner.handle(
                f"{context_summary}\n\nQUESTION:\n{message}",
                filtered_schema,
                self.dialect,
                last_metric=self._last_metric,
                model=model  # Pass model if needed
            )
            print("[DatabaseAgent] Planner instruction generated:\n", planner_instruction)

            generator = SQLGeneratorAgent(
                client=client,
                allowed_tables=allowed_tables,
                table_columns=table_columns
            )
            sql = generator.generate_sql(message, model=model, model_id=model_id, extra=extra)
            print("[DatabaseAgent] Generated SQL:\n", sql)

            validator = SQLValidatorAgent()
            validator.validate(sql)
            print("[DatabaseAgent] SQL validation passed.")

            executor = SQLExecutorAgent({self.db_id: self.config})
            rows = executor.handle(sql, self.db_id)
            print(f"[DatabaseAgent] SQL executed. Rows returned: {len(rows)}")

            summariser = SQLResultSummarizerAgent(client)
            summary = summariser.handle_result(rows, original_question=message, model=model, model_id=model_id, extra=extra)

            self._persist_metric(sql)
            print("[DatabaseAgent] Query processing complete.\n")

            return (
                f"SQL Query Executed:\n{sql}\n\n"
                f"Summary:\n{summary}\n\n"
                f"Results:\n{self._format_sql_rows(rows)}"
            )

        except Exception as e:
            print("[DatabaseAgent] ERROR:", str(e))
            return f"[DatabaseAgent] ERROR: {e}"

    @staticmethod
    def _format_sql_rows(rows: list, max_rows: int = 10) -> str:
        """
        Formats SQL query result rows for display.
        Args:
            rows (list): List of result rows (dicts).
            max_rows (int, optional): Maximum number of rows to display.
        Returns:
            str: Formatted string of rows or error message.
        """
        if not rows:
            return "No rows returned."
        if isinstance(rows, list) and "error" in rows[0]:
            return f"SQL Execution Error: {rows[0]['error']}"

        headers = list(rows[0].keys())
        header_line = " | ".join(headers)
        divider = "-|-".join("-" * len(h) for h in headers)
        body = [" | ".join(str(row[h]) for h in headers) for row in rows[:max_rows]]
        return "\n".join([header_line, divider, *body])

    def _persist_metric(self, sql: str) -> None:
        """
        Persists the last metric (aggregation and column) found in the SQL query for context.
        Args:
            sql (str): The SQL query string.
        """
        m = re.search(r"\b(SUM|AVG|COUNT|MIN|MAX)\s*\(\s*\[?([^\]\)]+)\]?\s*\)", sql, re.IGNORECASE)
        if m:
            self._last_metric = {"agg": m.group(1).upper(), "col": m.group(2).strip()}
            print("[DatabaseAgent] Persisted metric:", self._last_metric)
