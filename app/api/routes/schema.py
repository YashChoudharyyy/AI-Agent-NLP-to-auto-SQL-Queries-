from fastapi import APIRouter, HTTPException, Request
from app.db.schema_fetcher_agent import SchemaFetcherAgent
from app.api.schemas import SchemaPayload  
from pymongo import MongoClient
from typing import Optional
import os
from dotenv import load_dotenv
from app.api.routes.db import db_configs_collection  # Import your MongoDB DB config collection

router = APIRouter(prefix="", tags=["schema"])

# MongoDB setup
load_dotenv()
MONGO_URI = os.getenv("MONGO_URI")
if not MONGO_URI:
    raise ValueError("❌ MONGO_URI is not set in your .env file.")

client = MongoClient(MONGO_URI)
db = client[os.getenv("MONGO_DB_NAME", "chatgpt_memory")]
schemas_collection = db["schema"]
view_schemas_collection = db["view_schema"]

def schema_doc_or_404(db_id: str):
    doc = schemas_collection.find_one({"db_id": db_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Schema not found")
    doc.pop("_id", None)
    return doc["schema"] if "schema" in doc else doc

def filter_enabled_tables_and_columns(schema):
    """Recursively filter out disabled tables and columns from the schema list."""
    enabled_tables = []
    for table in schema:
        if not table.get("enabled", True):
            continue
        # Filter columns if present
        if "columns" in table:
            table["columns"] = [col for col in table["columns"] if col.get("enabled", True)]
        enabled_tables.append(table)
    return enabled_tables

@router.get("/schema/{db_id}")
def get_cached_schema(db_id: str):
    """
    Retrieves the schema for a given database from MongoDB.
    """
    return schema_doc_or_404(db_id)

@router.put("/schema/{db_id}")
async def update_schema(db_id: str, request: Request):
    """
    Updates the schema document for a given database in MongoDB.
    Saves the schema as-is, including both enabled and disabled tables/columns.
    """
    try:
        body = await request.json()
        result = schemas_collection.update_one(
            {"db_id": db_id},
            {"$set": {"schema": body}},
            upsert=True
        )
        return {"status": "Schema updated", "matched": result.matched_count, "modified": result.modified_count}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid schema format: {str(e)}")

@router.post("/save-view-schema")
async def save_view_schema(payload: SchemaPayload):
    """
    Saves the provided schema payload as a document in the view_schemas collection in MongoDB.
    Handles Pydantic models and nested models by converting them to dicts.
    Saves the schema as-is, including both enabled and disabled tables/columns.
    """
    def to_serializable(obj):
        if hasattr(obj, "model_dump"):  # Pydantic v2
            return obj.model_dump()
        elif hasattr(obj, "dict"):  # Pydantic v1
            return obj.dict()
        elif isinstance(obj, list):
            return [to_serializable(item) for item in obj]
        elif isinstance(obj, dict):
            return {k: to_serializable(v) for k, v in obj.items()}
        else:
            return obj

    schema = to_serializable(payload.schema)
    result = view_schemas_collection.insert_one({"schema": schema})
    return {"status": "success", "inserted_id": str(result.inserted_id)}