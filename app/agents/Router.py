from app.agents.base_agent import BaseAgent
from app.agents.GPT_Agent import GPTAgent
from app.agents.project_generation_agent import ProjectGenerationAgent
from app.db.DB_Agent import DatabaseAgent
from app.db.schema_fetcher_agent import SchemaFetcherAgent
from app.db.table_selector_agent import TableSelectorAgent
from openai import OpenAI
import os
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

class AgentRouter:
    """
    Routes incoming messages to the appropriate agent (e.g., GPT or DB agent) based on config.
    """
    def __init__(self, config: dict):
        """
        Initializes the AgentRouter with a database config and sets up agents.
        Args:
            config (dict): The database configuration.
        """
        print(f"[AgentRouter] Initializing agent for database: {config.get('name', 'Unknown')}")
        self.db_config = config
        self.schema_agent = SchemaFetcherAgent(config)

        db_agent = DatabaseAgent(client, config)
        gpt_agent = GPTAgent(client, db_agent)
        project_generation_agent = ProjectGenerationAgent(client)

        self.agents: list[BaseAgent] = [project_generation_agent, gpt_agent]

    def route(self, message: str, db_id: str, filtered_schema: list = None, chat_id: str = "default", context_summary: str = "", model: str = "gpt-4") -> str:
        """
        Routes a message to the first agent that can handle it.
        Args:
            message (str): The user message.
            db_id (str): The database identifier.
            filtered_schema (list, optional): Filtered schema for context.
            chat_id (str, optional): Chat session identifier.
            context_summary (str, optional): Context summary for the agent.
            model (str, optional): The LLM model key to use.
        Returns:
            str: The agent's response.
        Raises:
            RuntimeError: If no agent can handle the message.
        """
        for agent in self.agents:
            agent_name = agent.__class__.__name__
            print(f"[Router] Checking agent: {agent_name}")
            if agent.can_handle(message):
                print(f"[Router] Selected agent: {agent_name}")
                return agent.handle(
                    message,
                    db_id,
                    chat_id=chat_id,
                    filtered_schema=filtered_schema,
                    context_summary=context_summary,
                    model=model
                )
        raise RuntimeError("No agent could handle the message.")
