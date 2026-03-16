import pyodbc
from app.agents.base_agent import BaseAgent
import datetime
import decimal
import time

class SQLExecutorAgent(BaseAgent):
    """
    Agent that executes SQL queries against a database and serializes the results.
    """
    def __init__(self, db_config_map: dict):
        """
        Initializes the SQLExecutorAgent with a mapping of database configs.
        Args:
            db_config_map (dict): Mapping of db_id to config dict.
        """
        self.db_config_map = db_config_map  # {db_id: config}

    def can_handle(self, message: str) -> bool:
        """
        Determines if this agent can handle the message. Always returns False (explicit use only).
        Args:
            message (str): The user message.
        Returns:
            bool: Always False.
        """
        return False

    def handle(self, sql: str, db_id: str) -> list:
        """
        Executes the given SQL query for the specified database and returns the results.
        Args:
            sql (str): The SQL query to execute.
            db_id (str): The database identifier.
        Returns:
            list: List of result rows (dicts) or error dicts.
        """
        config = self.db_config_map.get(db_id)

        print("\n[SQLExecutor] db_id =", db_id)
        print(f"[SQLExecutor] Initialized for database: {config.get('name', 'Unknown')}")

        if not config:
            print("[SQLExecutor] ERROR: Config is missing!")
            return [{"error": f"Database config not found for ID '{db_id}'"}]

        required_keys = ['driver', 'server', 'port', 'database', 'username', 'password']
        for key in required_keys:
            if not config.get(key):
                raise ValueError(f"[SQLExecutor] Missing DB config parameter: {key}")

        conn_str = (
            f"DRIVER={{{config['driver']}}};"
            f"SERVER={config['server']},{config['port']};"
            f"DATABASE={config['database']};"
            f"UID={config['username']};"
            f"PWD={config['password']}"
        )

        print(f"[SQLExecutor] Connecting to database...")

        try:
            start_time = time.time()
            conn = pyodbc.connect(conn_str, timeout=10)
            cursor = conn.cursor()
            print(f"[SQLExecutor] Executing SQL:\n{sql}")
            cursor.execute(sql)

            columns = [column[0] for column in cursor.description]

            def serialize(value):
                if isinstance(value, (datetime.date, datetime.datetime)):
                    return value.isoformat()
                if isinstance(value, decimal.Decimal):
                    return float(value)
                if isinstance(value, bytes):
                    return value.decode('utf-8', errors='ignore')
                return value

            rows = [
                {col: serialize(val) for col, val in zip(columns, row)}
                for row in cursor.fetchall()
            ]

            elapsed = time.time() - start_time
            print(f"[SQLExecutor] Query complete. Returned {len(rows)} rows in {elapsed:.2f}s.")

            cursor.close()
            conn.close()
            return rows

        except pyodbc.OperationalError as oe:
            return [{"error": f"Operational error: {str(oe)}"}]
        except pyodbc.ProgrammingError as pe:
            return [{"error": f"SQL syntax or programming error: {str(pe)}"}]
        except Exception as e:
            return [{"error": f"Unexpected error: {str(e)}"}]
