from pydantic import BaseModel
from typing import List, Optional

class ChatRequest(BaseModel):
    """
    Request model for chat endpoint.
    Attributes:
        message (str): The user's message.
        db_id (str): The database identifier.
        chat_id (str): The chat session identifier.
        model (str, optional): The LLM model key to use (e.g., 'gpt-4', 'deepseek-v3').
    """
    message: str
    db_id: str
    chat_id: str
    model: str = "gpt-4"  # Default to OpenAI GPT-4 if not specified

class DBConfig(BaseModel):
    """
    Request model for database configuration.
    Attributes:
        id (str): Unique identifier for the DB config.
        name (str): Human-readable name.
        driver (str): DB driver.
        server (str): DB server address.
        port (str): DB port.
        database (str): DB name.
        username (str): DB username.
        password (str): DB password.
    """
    id: str
    name: str
    driver: str
    server: str
    port: str
    database: str
    username: str
    password: str 

# --- SCHEMA MODELS FOR VIEW SCHEMA ---

class FieldSchema(BaseModel):
    id: int
    name: str
    aiDescription: Optional[str] = ""
    enabled: bool

class ModuleSchema(BaseModel):
    id: int
    name: str
    aiDescription: Optional[str] = ""
    enabled: bool
    fields: List[FieldSchema]

class AppSchema(BaseModel):
    id: int
    name: str
    aiDescription: Optional[str] = ""
    enabled: bool
    modules: List[ModuleSchema]

class WorkspaceSchema(BaseModel):
    id: int
    name: str
    aiDescription: Optional[str] = ""
    enabled: bool
    apps: List[AppSchema]

class SchemaPayload(BaseModel):
    """
    Request model for saving a view schema.
    Accepts a list of workspace schemas.
    """
    schema: List[WorkspaceSchema]