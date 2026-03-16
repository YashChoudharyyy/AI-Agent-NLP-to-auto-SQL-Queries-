from fastapi import FastAPI, HTTPException, Request, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Dict
from pathlib import Path
import json
import os
import re
from dotenv import load_dotenv
from openai import OpenAI
from bson import ObjectId

# === Load ENV ===
load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# === Import agents ===
from app.agents.Router import AgentRouter
from app.agents.project_generation_agent import ProjectGenerationAgent
from app.db.schema_fetcher_agent import SchemaFetcherAgent
from app.utils.chat_store import ChatStore
from app.utils.context_agent import ContextAgent
from app.api.routes import chat as chat_router_module, db as db_router_module, schema as schema_router_module
from app.api.schemas import ChatRequest, DBConfig

app = FastAPI()

# === Chat Memory & Context ===
chat_store = ChatStore()
context_agent = ContextAgent(chat_store, client)

# === Document Generation Agent ===
project_generation_agent = ProjectGenerationAgent(client)

# === Agent Registry ===
agent_registry: Dict[str, AgentRouter] = {}

# === CORS ===
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# === Directories for DB & Schema ===
DB_CONFIG_DIR = Path("db_configs")
DB_CONFIG_DIR.mkdir(exist_ok=True)
# SCHEMA_CACHE_DIR and related logic removed

# === Models ===
# (DBConfig definition removed; now imported from schemas)

# === Utility Functions ===
def generate_document(question: str, type: int = 2) -> str:
    """
    Utility function to generate documents directly.
    Args:
        question (str): The user's request/question
        type (int): Document type (1 for legal, 2 for general)
    Returns:
        str: Generated document in JSON format
    """
    try:
        return project_generation_agent._generate_project(question, type)
    except Exception as e:
        return f"❌ Error generating document: {str(e)}"

# === On startup: Load agent configs ===
@app.on_event("startup")
def load_agents_from_disk():
    """
    Loads all database agent configurations from disk into the agent registry on startup.
    """
    for config_file in DB_CONFIG_DIR.glob("*.json"):
        with open(config_file) as f:
            db_config = json.load(f)
            print(f"[FastAPI] Loaded DB config: {db_config['name']} (ID: {db_config['id']})")
            agent_registry[db_config["id"]] = AgentRouter(db_config)

# Inject shared dependencies into routers
chat_router_module.chat_store = chat_store
chat_router_module.context_agent = context_agent
chat_router_module.agent_registry = agent_registry
chat_router_module.project_generation_agent = project_generation_agent
db_router_module.DB_CONFIG_DIR = DB_CONFIG_DIR
db_router_module.agent_registry = agent_registry
# schema_router_module.SCHEMA_CACHE_DIR = SCHEMA_CACHE_DIR  # Removed
schema_router_module.DB_CONFIG_DIR = DB_CONFIG_DIR

# Register routers
app.include_router(chat_router_module.router)
app.include_router(db_router_module.router)
app.include_router(schema_router_module.router)
