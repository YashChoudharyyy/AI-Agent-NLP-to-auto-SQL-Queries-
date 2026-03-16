import re

class SQLGeneratorAgent:
    def __init__(self, client, allowed_tables, table_columns):
        """
        :param client: OpenAI client instance
        :param allowed_tables: list of allowed table names
        :param table_columns: dict {table_name: [column1, column2, ...]}
        """
        self.client = client
        self.allowed_tables = allowed_tables
        self.table_columns = table_columns

    def build_schema_prompt(self):
        """Construct schema description from allowed tables and columns."""
        schema_sections = []
        for table in self.allowed_tables:
            columns = self.table_columns.get(table, [])
            section = f"Table: {table}\nColumns: {', '.join(columns)}"
            schema_sections.append(section)
        return "\n\n".join(schema_sections)

    def extract_sql(self, llm_output):
        """Extract actual SQL query from LLM output."""
        code_block_pattern = re.compile(r"```(?:sql)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)
        match = code_block_pattern.search(llm_output)
        if match:
            return match.group(1).strip()
        else:
            # Fallback: assume entire response is SQL
            return llm_output.strip()

    def generate_sql(self, question, model="gpt-4", model_id=None, extra=None):
        schema_context = self.build_schema_prompt()

        prompt = (
            "You are an expert SQL generator. Generate a safe, read-only SQL Server query.\n"
            "Avoid all INSERT, UPDATE, DELETE, DROP, or TRUNCATE statements.\n"
            "Always generate SELECT or WITH statements only.\n\n"
            f"Database Schema:\n{schema_context}\n\n"
            f"User Question:\n{question}\n\n"
            "SQL Query:"
        )

        print("\n[SQLGeneratorAgent] Generated prompt for LLM:\n", prompt)

        model_to_use = model_id if model_id else model
        extra = extra or {}
        response = self.client.chat.completions.create(
            model=model_to_use,
            messages=[
                {"role": "system", "content": "You are a helpful AI that generates SQL Server queries."},
                {"role": "user", "content": prompt}
            ],
            **extra
        )

        raw_response = response.choices[0].message.content.strip()
        print("\n[SQLGeneratorAgent] Raw LLM Output:\n", raw_response)

        # Extract SQL from markdown or plain text
        generated_sql = self.extract_sql(raw_response)
        print("\n[SQLGeneratorAgent] Extracted SQL after cleanup:\n", generated_sql)

        # Safety enforcement
        if not re.match(r'^\s*(SELECT|WITH)\b', generated_sql, re.IGNORECASE):
            raise ValueError("Unsafe SQL blocked after generation.")

        return generated_sql
