import re

class SQLValidatorAgent:
    def __init__(self):
        self.safe_pattern = re.compile(r'^\s*(SELECT|WITH)\b', re.IGNORECASE)
        self.dangerous_keywords = [
            'INSERT', 'UPDATE', 'DELETE', 'DROP', 'ALTER',
            'TRUNCATE', 'EXEC', 'MERGE', 'CALL', 'GRANT', 'REVOKE'
        ]

    def validate(self, sql_query):
        """Allow only read-only SQL."""
        if not self.safe_pattern.match(sql_query.strip()):
            raise ValueError("Blocked: Query must start with SELECT or WITH.")

        lowered_sql = sql_query.lower()
        for keyword in self.dangerous_keywords:
            if keyword.lower() in lowered_sql:
                raise ValueError(f"Blocked: Dangerous SQL keyword detected ({keyword}).")

        return True
