import pyodbc
from app.agents.base_agent import BaseAgent
import json
import re
from pymongo import MongoClient
import os
from dotenv import load_dotenv


class SchemaFetcherAgent(BaseAgent):
    """
    Agent that fetches and caches the schema for a database, with filtering and description utilities.
    Now uses MongoDB for schema storage instead of local files.
    """
    def __init__(self, config: dict):
        """
        Initializes the SchemaFetcherAgent with a database configuration.
        Args:
            config (dict): The database configuration.
        """
        self.config = config
        self.conn_str = (
            f"DRIVER={{{config['driver']}}};"
            f"SERVER={config['server']},{config['port']};"
            f"DATABASE={config['database']};"
            f"UID={config['username']};"
            f"PWD={config['password']}"
        )
        # MongoDB setup
        load_dotenv()
        MONGO_URI = os.getenv("MONGO_URI")
        if not MONGO_URI:
            raise ValueError("❌ MONGO_URI is not set in your .env file.")
        self.client = MongoClient(MONGO_URI)
        self.db = self.client[os.getenv("MONGO_DB_NAME", "chatgpt_memory")]
        self.schemas_collection = self.db["schema"]
        self.db_id = config.get("id")

    def can_handle(self, message: str) -> bool:
        """
        Determines if this agent can handle the message. Always returns False (explicit use only).
        Args:
            message (str): The user message.
        Returns:
            bool: Always False.
        """
        return False

    def _extract_aliases(self, table_name: str) -> list:
        """
        Extracts alias candidates from table name parts.
        Args:
            table_name (str): The table name.
        Returns:
            list: List of alias candidates.
        """
        parts = table_name.replace('-', '_').split('_')
        ignore = {"data", "report", "reports", "tbl", "table", "consolidated", "daily"}
        return [p.lower() for p in parts if p.lower() not in ignore]

    def _generate_table_description(self, table_name: str, column_names: list, sample_data: list) -> str:
        """
        Generates a table description string with aliases and sample columns.
        Args:
            table_name (str): The table name.
            column_names (list): List of column names.
            sample_data (list): List of sample data dicts.
        Returns:
            str: Table description.
        """
        aliases = self._extract_aliases(table_name)
        alias_text = f"Aliases: {', '.join(sorted(aliases))}" if aliases else ""
        sample_keys = list(sample_data[0].keys()) if sample_data else column_names[:3]
        column_text = ', '.join(sample_keys)
        return f"Table with columns like: {column_text}. {alias_text}".strip()

    def _fetch_schema(self):
        """
        Fetches the schema from the database and saves it to disk.
        Returns:
            list or str: The schema as a list of tables, or error message as string.
        """
        try:
            conn = pyodbc.connect(self.conn_str, timeout=5)
            cursor = conn.cursor()
            cursor.execute("SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE = 'BASE TABLE'")
            tables = [row[0] for row in cursor.fetchall()]

            schema_output = []
            print(f"[SchemaFetcher] Found {len(tables)} tables.")

            for table in tables:
                print(f"[SchemaFetcher] Inspecting table: {table}")
                cursor.execute("SELECT COLUMN_NAME, DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = ?", table)
                columns = cursor.fetchall()
                column_names = [col[0] for col in columns]

                try:
                    cursor.execute(f"SELECT TOP 5 * FROM [{table}]")
                    rows = cursor.fetchall()
                    sample_data = [
                        dict(zip([col[0] for col in cursor.description], row))
                        for row in rows
                    ]
                except Exception as e:
                    print(f"Could not fetch sample data for {table}: {e}")
                    sample_data = []

                column_descriptions = []
                for col_name, col_type in columns:
                    desc = f"Stores {col_name.replace('_', ' ').lower()} value"
                    column_descriptions.append({
                        "name": col_name,
                        "type": col_type,
                        "description": desc,
                        "enabled": True
                    })

                table_description = self._generate_table_description(table, column_names, sample_data)

                schema_output.append({
                    "table": table,
                    "enabled": True,
                    "description": table_description,
                    "columns": column_descriptions
                })

            conn.close()
            # Upsert schema to MongoDB
            self.schemas_collection.update_one(
                {"db_id": self.db_id},
                {"$set": {"schema": schema_output}},
                upsert=True
            )
            print(f"[SchemaFetcher] Schema upserted to MongoDB for db_id={self.db_id}")
            return schema_output

        except Exception as e:
            return f"[SchemaFetcherAgent] ERROR: {e}"

    def filter_enabled_tables_and_columns(self, schema):
        """Recursively filter out disabled tables and columns from the schema list."""
        enabled_tables = []
        for table in schema:
            if not table.get("enabled", True):
                continue
            # Deep copy to avoid mutating the original
            filtered_table = dict(table)
            if "columns" in filtered_table:
                filtered_table["columns"] = [col for col in filtered_table["columns"] if col.get("enabled", True)]
            enabled_tables.append(filtered_table)
        return enabled_tables

    def handle(self, message: str = "", raw: bool = False, filter_message: str = None):
        """
        Handles schema retrieval and filtering for a given message.
        Always fetches from MongoDB. If not found, fetches from DB and stores in MongoDB.
        Args:
            message (str, optional): The user message for filtering.
            raw (bool, optional): If True, return raw schema list; else, return JSON string.
            filter_message (str, optional): Message to filter schema.
        Returns:
            list or str: Filtered schema or error message.
        """
        doc = self.schemas_collection.find_one({"db_id": self.db_id})
        if doc and "schema" in doc:
            schema = doc["schema"]
        else:
            schema = self._fetch_schema()

        if isinstance(schema, str):
            return schema

        if filter_message:
            filtered = self._filter_schema(schema, filter_message)
            print(f"[SchemaFetcher] Selected tables: {[t['table'] for t in filtered]}")
            token_estimate = len(json.dumps(filtered)) // 4
            print(f"[SchemaFetcherAgent] Filtered schema has ~{token_estimate} tokens")
            return filtered if raw else json.dumps(filtered, indent=2)

        # Only return enabled tables/columns for prompt execution (raw=True)
        if raw:
            return self.filter_enabled_tables_and_columns(schema)
        return json.dumps(schema, indent=2)

    def _should_exclude_by_description(self, table: str, description: str, query_keywords: set) -> bool:
        """
        Determines if a table should be excluded based on its description and query keywords.
        Args:
            table (str): Table name.
            description (str): Table description.
            query_keywords (set): Set of keywords from the query.
        Returns:
            bool: True if table should be excluded, False otherwise.
        """
        desc = description.lower()
        table = table.lower()

        redirect_patterns = [
            r"only use (this )?for ([a-zA-Z0-9 _()-]+)",
            r"meant for ([a-zA-Z0-9 _()-]+)",
            r"used for ([a-zA-Z0-9 _()-]+)",
            r"intended for ([a-zA-Z0-9 _()-]+)"
        ]

        for pattern in redirect_patterns:
            matches = re.findall(pattern, desc)
            for match in matches:
                if isinstance(match, tuple):
                    match = match[-1]
                redirect_topic = match.strip().lower()
                redirect_keywords = set(re.findall(r"\w+", redirect_topic))
                if not redirect_keywords & query_keywords:
                    print(f"{table} excluded: only meant for '{redirect_topic}', which isn't in query")
                    return True

        if any(x in desc for x in ["backup", "alias of", "deprecated"]):
            print(f"{table} excluded due to backup/alias/deprecated")
            return True

        return False

    def _filter_schema(self, full_schema: list, message: str) -> list:
        """
        Filters the schema based on the user message and table descriptions.
        Args:
            full_schema (list): The full schema list.
            message (str): The user message.
        Returns:
            list: Filtered list of tables.
        """
        keywords = set(re.findall(r'\w+', message.lower()))
        matched_tables = []
        redirect_map = {}

        for table_data in full_schema:
            table = table_data["table"]
            desc = table_data.get("description", "").lower()
            for pattern in [
                r"only use (this )?for ([a-zA-Z0-9 _()-]+)",
                r"meant for ([a-zA-Z0-9 _()-]+)",
                r"used for ([a-zA-Z0-9 _()-]+)"
            ]:
                matches = re.findall(pattern, desc)
                for match in matches:
                    target = match[-1] if isinstance(match, tuple) else match
                    redirect_map.setdefault(target.lower().strip(), []).append(table)

        for table_data in full_schema:
            if not table_data.get("enabled", True):
                continue

            table = table_data["table"]
            name_lower = table.lower()
            desc_lower = table_data.get("description", "").lower()

            disallowed = ["temp", "consolidated", "deprecated", "backup", "archive"]
            if any(bad in name_lower for bad in disallowed):
                if not any(bad in message.lower() for bad in disallowed):
                    print(f"Skipping '{table}' due to disallowed keyword.")
                    continue

            if self._should_exclude_by_description(table, desc_lower, keywords):
                continue

            alias_match = any(f"aliases: {kw}" in desc_lower for kw in keywords)
            exact_match = any(kw == name_lower for kw in keywords)
            fuzzy_match = any(kw in desc_lower for kw in keywords)

            if not (exact_match or alias_match or fuzzy_match):
                continue

            score = 1
            if any(t for k in keywords for t in redirect_map.get(k, []) if t.lower() == name_lower):
                score += 10

            matched_tables.append((score, table_data))

        matched_tables.sort(reverse=True, key=lambda x: x[0])

        explicit_multi_table = any(word in message.lower() for word in [
            "compare", "and", "union", "between", "vs", "versus", "difference", "multiple", "all"
        ])
        max_tables = 5 if explicit_multi_table else 1

        top = [entry[1] for entry in matched_tables[:max_tables]]
        print(f"Final selected tables: {[t['table'] for t in top]}")
        return top
