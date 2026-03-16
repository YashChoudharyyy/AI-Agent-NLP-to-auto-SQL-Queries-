from fastapi import APIRouter, HTTPException, Body, File, UploadFile, Request, Form
from bson import ObjectId
from app.utils.chat_store import ChatStore
from app.utils.context_agent import ContextAgent
from app.agents.Router import AgentRouter
from typing import Dict, Optional, List
import re
from app.api.schemas import ChatRequest
from app.agents.project_generation_agent import ProjectGenerationAgent
import traceback
import pdfplumber
import docx
import pandas as pd
from io import BytesIO
import uuid
import logging

router = APIRouter(prefix="", tags=["chat"])

# Dependencies (injected from main.py)
chat_store: Optional[ChatStore] = None
context_agent: Optional[ContextAgent] = None
agent_registry: Optional[Dict[str, AgentRouter]] = None
project_generation_agent: Optional[ProjectGenerationAgent] = None

logger = logging.getLogger("uvicorn.error")

# ============================================================
# CHAT ENDPOINTS
# ============================================================

@router.post("/chat")
async def chat(request: ChatRequest):
    if chat_store is None or context_agent is None or agent_registry is None:
        raise HTTPException(status_code=500, detail="Chat dependencies not initialized.")

    print("=" * 50)
    print(f"[Chat] Received: {request.message} for DB: {request.db_id} "
          f"(chat_id={request.chat_id}) [model={request.model}]")

    chat_store.save_message(request.chat_id, "user", request.message)
    context = context_agent.handle(request.chat_id, model=request.model)

    if request.db_id == "all" or not request.db_id:
        responses = []
        for db_id, agent in agent_registry.items():
            try:
                print(f"\n🔍 Handling DB: {db_id}")
                response = agent.route(
                    request.message,
                    db_id,
                    chat_id=request.chat_id,
                    context_summary=context,
                    model=request.model
                )
                responses.append({
                    "db": db_id,
                    "status": "success",
                    "reply": response
                })
            except Exception as e:
                responses.append({
                    "db": db_id,
                    "status": "error",
                    "error": str(e)
                })

        chat_store.save_message(request.chat_id, "agent", str(responses))
        return {"outputs": responses}

    # Single DB
    agent = agent_registry.get(request.db_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    try:
        print(f"\n🔍 Handling DB: {request.db_id}")
        reply = agent.route(
            request.message,
            request.db_id,
            chat_id=request.chat_id,
            context_summary=context,
            model=request.model
        )
        chat_store.save_message(request.chat_id, "agent", reply)
        return {
            "outputs": [{
                "db": request.db_id,
                "status": "success",
                "reply": reply
            }]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/chat-sessions")
def create_chat_session():
    if chat_store is None:
        raise HTTPException(status_code=500, detail="Chat dependencies not initialized.")
    chat_id = chat_store.create_session("New Chat")
    return {"chat_id": chat_id}


@router.get("/chat-sessions")
def get_all_sessions():
    if chat_store is None:
        raise HTTPException(status_code=500, detail="Chat dependencies not initialized.")
    sessions = chat_store.list_sessions()
    for s in sessions:
        s["_id"] = str(s["_id"])
    return {"sessions": sessions}


@router.get("/chats/{chat_id}")
def get_messages_for_session(chat_id: str):
    if chat_store is None:
        raise HTTPException(status_code=500, detail="Chat dependencies not initialized.")
    return {"messages": chat_store.get_messages(chat_id)}


@router.delete("/chat-sessions/{chat_id}")
def delete_chat_session(chat_id: str):
    if chat_store is None:
        raise HTTPException(status_code=500, detail="Chat dependencies not initialized.")
    chat_store.sessions.delete_one({"_id": ObjectId(chat_id)})
    chat_store.messages.delete_many({"chat_id": chat_id})
    return {"status": "deleted"}


@router.put("/chat-sessions/{chat_id}")
def rename_chat_session(chat_id: str, body: dict = Body(...)):
    if chat_store is None:
        raise HTTPException(status_code=500, detail="Chat dependencies not initialized.")
    new_name = body.get("name", "").strip()
    if not new_name:
        raise HTTPException(status_code=400, detail="Name cannot be empty.")
    result = chat_store.sessions.update_one(
        {"_id": ObjectId(chat_id)},
        {"$set": {"title": new_name}}
    )
    if result.modified_count:
        return {"status": "renamed"}
    raise HTTPException(status_code=404, detail="Chat session not found")


# ============================================================
# FILE INGESTION / PROJECT GENERATION ENDPOINTS
# ============================================================

@router.post("/upload-file")
async def upload_file(file: UploadFile = File(...)):
    """
    Ingest a file into the ProjectGenerationAgent with unique file_id.
    """
    if project_generation_agent is None:
        raise HTTPException(status_code=500, detail="Project generation agent not initialized.")

    try:
        contents = await file.read()
        filename = file.filename
        file_id = str(uuid.uuid4())

        text = contents.decode("utf-8", errors="ignore")
        project_generation_agent.ingest_doc(file_id=file_id, filename=filename, content=text)

        logger.info(f"ProjectGenerationAgent: Ingested {filename} under file_id={file_id}")

        return {
            "stage": "ingestion",
            "status": "success",
            "file_id": file_id,
            "filename": filename,
            "message": f"File '{filename}' ingested successfully."
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error uploading file: {str(e)}")


@router.post("/generate-project")
async def generate_project_endpoint(
    project_description: str = Form(...),
    project_type: str = Form("basic"),
    workspace: str = Form(""),
    attachments: Optional[List[UploadFile]] = File(None),
):
    """
    Generates a project specification (JSON) with separate outputs:
    - ingestion (files)
    - context search
    - final project generation
    """
    if project_generation_agent is None:
        raise HTTPException(status_code=500, detail="❌ Project generation agent not initialized.")

    try:
        # ----------- 1. VALIDATION ------------
        allowed_types = {"scrum", "business", "basic"}
        if project_type not in allowed_types:
            project_type = "basic"

        prompt_map = {
            "scrum": f"Create a comprehensive Scrum project plan for: {project_description}.",
            "business": f"Create a business solution project plan for: {project_description}.",
            "basic": f"Create a basic project plan for: {project_description}.",
        }
        prompt = prompt_map[project_type]
        if workspace:
            prompt += f"\n\nWorkspace Context: {workspace}"

        ingestion_results = []
        context_output = ""
        file_ids: List[str] = []

        # ----------- 2. ATTACHMENTS (INGESTION) ------------
        async def extract_file_content(file: UploadFile) -> str:
            content = await file.read()
            if file.filename.endswith((".txt", ".csv", ".md")):
                return content.decode("utf-8", errors="ignore")
            if file.filename.endswith(".pdf"):
                with pdfplumber.open(BytesIO(content)) as reader:
                    return " ".join([page.extract_text() or "" for page in reader.pages])
            if file.filename.endswith(".docx"):
                doc = docx.Document(BytesIO(content))
                return "\n".join([para.text for para in doc.paragraphs if para.text.strip()])
            if file.filename.endswith((".xlsx", ".xls")):
                excel_data = pd.read_excel(BytesIO(content), sheet_name=None)
                return "\n".join([df.to_csv(index=False) for _, df in excel_data.items()])
            return content.decode("utf-8", errors="ignore")

        if attachments:
            for file in attachments:
                try:
                    text_content = await extract_file_content(file)
                    file_id = str(uuid.uuid4())
                    file_ids.append(file_id)
                    project_generation_agent.ingest_doc(
                        file_id=file_id,
                        filename=file.filename,
                        content=text_content
                    )
                    logger.info(f"ProjectGenerationAgent: Ingested {file.filename} under file_id={file_id}")
                    ingestion_results.append({
                        "file_id": file_id,
                        "filename": file.filename,
                        "status": "ingested"
                    })
                except Exception as e:
                    ingestion_results.append({
                        "filename": file.filename,
                        "status": "error",
                        "error": str(e)
                    })

        # ----------- 3. CONTEXT SEARCH ------------
        if file_ids:
            search_results = project_generation_agent.query_relevant_docs(
                project_description, top_k=3, file_ids=file_ids
            )
            if search_results:
                chunks = []
                for r in search_results:
                    payload = getattr(r, "payload", {}) or {}
                    filename = payload.get("filename") or "unknown"
                    content = payload.get("content") or ""
                    if content:
                        snippet = content if len(content) <= 2000 else content[:2000] + "..."
                        chunks.append(f"Source: {filename}\n{snippet}")
                context_output = "\n\n".join(chunks)
                if context_output.strip():
                    prompt += f"\n\nRelevant Information from Attachments:\n{context_output}"

        # ----------- 4. PROJECT GENERATION ------------
        try:
            project = project_generation_agent.generate_full_project(prompt, file_ids)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"LLM generation failed: {str(e)}")

        return {
            "outputs": [
                {
                    "stage": "ingestion",
                    "files": ingestion_results
                },
                {
                    "stage": "search",
                    "query": project_description,
                    "context_used": bool(context_output),
                    "context": context_output if context_output else None
                },
                {
                    "stage": "generation",
                    "project_type": project_type,
                    "workspace": workspace,
                    "project": project
                }
            ]
        }

    except Exception as e:
        logger.exception("Error in /generate-project")
        raise HTTPException(status_code=500, detail=f"Error generating project: {str(e)}")
