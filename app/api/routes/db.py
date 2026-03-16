from fastapi import APIRouter, HTTPException
from app.agents.Router import AgentRouter
from app.db.schema_fetcher_agent import SchemaFetcherAgent
from fastapi.responses import JSONResponse
from app.api.schemas import DBConfig
from pymongo import MongoClient
import os
from dotenv import load_dotenv

router = APIRouter(prefix="", tags=["db"])

# MongoDB setup
load_dotenv()
MONGO_URI = os.getenv("MONGO_URI")
if not MONGO_URI:
    raise ValueError("❌ MONGO_URI is not set in your .env file.")
client = MongoClient(MONGO_URI)
db = client[os.getenv("MONGO_DB_NAME", "chatgpt_memory")]
db_configs_collection = db["db_configs"]

agent_registry = None  # Will be set in main.py

@router.post("/connect-db")
def connect_db(config: DBConfig):
    """
    Saves a new database configuration to MongoDB and registers a new agent.
    Args:
        config (DBConfig): The database configuration sent from the frontend.
    Returns:
        dict: Status message indicating success.
    """
    db_configs_collection.update_one(
        {"id": config.id},
        {"$set": config.dict()},
        upsert=True
    )
    agent = AgentRouter(config.dict())
    agent_registry[config.id] = agent
    return {"status": "DB config saved"}

@router.delete("/delete-db/{db_id}")
def delete_db_config(db_id: str):
    """
    Deletes a database configuration from MongoDB and removes its agent from the registry.
    """
    result = db_configs_collection.delete_one({"id": db_id})
    agent_registry.pop(db_id, None)
    if result.deleted_count:
        return {"status": f"Deleted {db_id}"}
    return {"error": "DB not found"}

@router.get("/dbs")
def list_databases():
    """
    Lists all saved database configurations from MongoDB.
    """
    dbs = list(db_configs_collection.find({}, {"_id": 0}))
    return JSONResponse(content=dbs) 