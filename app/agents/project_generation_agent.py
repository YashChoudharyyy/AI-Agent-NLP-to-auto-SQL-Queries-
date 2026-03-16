import logging
import uuid
import json
from pathlib import Path
from typing import List, Optional, Dict, Any

import docx
import pdfplumber
import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI
from qdrant_client import QdrantClient
from qdrant_client.http import models as rest
from qdrant_client.models import PointStruct

from app.agents.base_agent import BaseAgent

load_dotenv()

# -------------------- Logging Setup --------------------
logger = logging.getLogger("ProjectGenerationAgent")
logger.setLevel(logging.DEBUG)

if not logger.handlers:
    ch = logging.StreamHandler()
    ch.setLevel(logging.DEBUG)
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    ch.setFormatter(formatter)
    logger.addHandler(ch)

for lib in ["qdrant_client", "urllib3", "httpx", "pymongo"]:
    logging.getLogger(lib).setLevel(logging.WARNING)


# -------------------- FileLoader --------------------
class FileLoader:
    """Utility class to extract text from supported file formats."""

    @staticmethod
    def load_file(file_path: str) -> str:
        ext = Path(file_path).suffix.lower()
        logger.info(f"Loading file: {file_path} (ext={ext})")

        loaders = {
            ".pdf": FileLoader._load_pdf,
            ".docx": FileLoader._load_docx,
            ".csv": FileLoader._load_spreadsheet,
            ".xlsx": FileLoader._load_spreadsheet,
            ".xls": FileLoader._load_spreadsheet,
            ".txt": FileLoader._load_text,
            ".md": FileLoader._load_text,
        }

        if ext not in loaders:
            logger.error(f"Unsupported file type: {ext}")
            raise ValueError(f"Unsupported file type: {ext}")

        return loaders[ext](file_path)

    @staticmethod
    def _load_pdf(file_path: str) -> str:
        logger.debug("Extracting text from PDF with pdfplumber...")
        text = []
        try:
            with pdfplumber.open(file_path) as pdf:
                for i, page in enumerate(pdf.pages, start=1):
                    page_text = page.extract_text() or ""
                    if page_text.strip():
                        logger.debug(f"Extracted text from PDF page {i}")
                        text.append(page_text)
        except Exception as e:
            logger.error(f"Failed to extract PDF {file_path}: {e}", exc_info=True)
        return "\n".join(text)

    @staticmethod
    def _load_docx(file_path: str) -> str:
        logger.debug("Extracting text from DOCX...")
        try:
            doc = docx.Document(file_path)
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            logger.debug(f"Extracted {len(paragraphs)} paragraphs from DOCX")
            return "\n".join(paragraphs)
        except Exception as e:
            logger.error(f"Failed to extract DOCX {file_path}: {e}", exc_info=True)
            return ""

    @staticmethod
    def _load_spreadsheet(file_path: str) -> str:
        logger.debug("Extracting text from Spreadsheet with pandas...")
        try:
            if file_path.endswith(".csv"):
                df = pd.read_csv(file_path)
                return df.to_string(index=False)

            sheets = pd.read_excel(file_path, sheet_name=None)
            parts = []
            for name, df in sheets.items():
                logger.debug(f"Reading sheet: {name}")
                parts.append(f"--- Sheet: {name} ---\n{df.to_string(index=False)}")
            return "\n\n".join(parts)
        except Exception as e:
            logger.error(f"Failed to extract Spreadsheet {file_path}: {e}", exc_info=True)
            return ""

    @staticmethod
    def _load_text(file_path: str) -> str:
        logger.debug("Reading plain text/markdown file...")
        try:
            return Path(file_path).read_text(encoding="utf-8")
        except Exception as e:
            logger.error(f"Failed to read text file {file_path}: {e}", exc_info=True)
            return ""


# -------------------- ProjectGenerationAgent --------------------
class ProjectGenerationAgent(BaseAgent):
    """Agent to generate project JSON specifications using LLM + Qdrant embeddings."""

    def __init__(self, llm_client: OpenAI, qdrant_url: str = "http://localhost:6333"):
        logger.info("Initializing ProjectGenerationAgent")
        self.llm = llm_client
        self.qdrant = QdrantClient(url=qdrant_url)
        self.collection = "project_files"
        self._init_qdrant()

    def _init_qdrant(self) -> None:
        logger.debug("Recreating Qdrant collection...")
        self.qdrant.recreate_collection(
            collection_name=self.collection,
            vectors_config=rest.VectorParams(size=1536, distance="Cosine"),
        )
        logger.info("Qdrant collection ready ✅")

    # -------------------- Abstract Method Implementations --------------------
    def can_handle(self, task_type: str) -> bool:
        """Decide if this agent can handle a given task type."""
        return task_type in ["metadata", "full_project"]

    def handle(self, task_type: str, message: str, file_ids: Optional[List[str]] = None) -> Dict[str, Any]:
        """Route task requests to the correct generator."""
        if task_type == "metadata":
            return self.generate_metadata(message, file_ids)
        elif task_type == "full_project":
            return self.generate_full_project(message, file_ids)
        else:
            raise ValueError(f"Unsupported task_type: {task_type}")

    # -------------------- Embeddings & Ingestion --------------------
    def embed_text(self, text: str) -> List[float]:
        if not text.strip():
            logger.warning("Skipping embedding: empty text")
            return []
        logger.debug("Creating embedding with OpenAI...")
        response = self.llm.embeddings.create(
            input=text, model="text-embedding-3-small"
        )
        return response.data[0].embedding

    def ingest_doc(self, file_id: str, filename: str, content: str) -> None:
        logger.info(f"[Ingest] Starting ingestion for {filename} (file_id={file_id})")
        if not content.strip():
            logger.warning(f"[Ingest] Skipping empty document: {filename}")
            return

        embedding = self.embed_text(content)
        if not embedding:
            logger.warning(f"[Ingest] No embedding generated for {filename}")
            return

        self.qdrant.upsert(
            collection_name=self.collection,
            points=[
                PointStruct(
                    id=str(uuid.uuid4()),
                    vector=embedding,
                    payload={"file_id": file_id, "filename": filename, "content": content},
                )
            ],
            wait=True,
        )
        logger.info(f"[Ingest] Completed ingestion for {filename}")

    def ingest_file(self, file_path: str) -> str:
        path = Path(file_path)
        logger.info(f"[IngestFile] Processing file: {path.name}")

        try:
            content = FileLoader.load_file(str(path))
            file_id = str(uuid.uuid4())
            self.ingest_doc(file_id, path.name, content)
            logger.info(f"[IngestFile] File {path.name} ingested (file_id={file_id})")
            return file_id
        except Exception as e:
            logger.error(f"[IngestFile] Failed for {path}: {e}", exc_info=True)
            return ""

    # -------------------- Query & Deletion --------------------
    def query_relevant_docs(self, message: str, file_ids: list = None, top_k: int = 5):
        must_conditions = []

        if file_ids:
            # Ensure it's a list, even if passed as a string
            if isinstance(file_ids, str):
                try:
                    import json
                    file_ids = json.loads(file_ids)  # Try parsing as JSON list
                except Exception:
                    file_ids = [file_ids]  # Fallback: wrap string into a list

            must_conditions.append(
                rest.FieldCondition(
                    key="file_id",
                    match=rest.MatchAny(any=file_ids)  # file_ids is guaranteed list
                )
            )

        query = rest.Filter(must=must_conditions) if must_conditions else None

        return self.qdrant.search(
            collection_name=self.collection,
            query_vector=self.embed_text(message),
            query_filter=query,
            limit=top_k  # <-- dynamically use top_k instead of hardcoding
        )



    def delete_files(self, file_ids: List[str]) -> None:
        if not file_ids:
            logger.debug("[Delete] No file_ids provided, skipping")
            return
        try:
            logger.info(f"[Delete] Removing {len(file_ids)} file(s) from Qdrant")
            self.qdrant.delete(
                collection_name=self.collection,
                points_selector=rest.FilterSelector(
                    filter=rest.Filter(
                        must=[rest.FieldCondition(key="file_id", match=rest.MatchAny(any=file_ids))]
                    )
                ),
            )
            logger.info(f"[Delete] Successfully removed: {file_ids}")
        except Exception as e:
            logger.error(f"[Delete] Failed for {file_ids}: {e}", exc_info=True)

    # -------------------- Generation Methods --------------------
    def generate_metadata(self, message: str, file_ids: Optional[List[str]] = None) -> Dict[str, Any]:
        """Generate only project metadata (name, description, requirements)."""
        context = self.query_relevant_docs(message, file_ids=file_ids)
        prompt = f"""
        You are a project analyst.
        Extract only the high-level project metadata from the request and context.

        User request: {message}
        Context: {context}

        Return JSON only:
        {{
          "name": "Project Name",
          "description": "High-level description",
          "requirements": ["req1", "req2"]
        }}
        """
        logger.info(f"[Metadata Prompt]\n{prompt}")

        response = self.llm.chat.completions.create(
            model="gpt-4",
            messages=[{"role": "system", "content": "Respond only with valid JSON."},
                      {"role": "user", "content": prompt}],
            max_tokens=600,
            temperature=0.2,
        )
        metadata = response.choices[0].message.content.strip()
        logger.info(f"[Metadata] Extracted metadata: {metadata}")

        try:
            return json.loads(metadata)
        except json.JSONDecodeError:
            logger.warning("[Metadata] Failed to parse JSON, returning raw string")
            return {"raw": metadata}

    def generate_full_project(self, message: str, file_ids: Optional[List[str]] = None) -> Dict[str, Any]:
        """Generate full project spec including metadata and tables."""
        context = self.query_relevant_docs(message, file_ids=file_ids)
        metadata = self.generate_metadata(message, file_ids)

        prompt = f"""
        You are a professional project generation assistant.
        Use the provided metadata and context to generate the full JSON specification.

        Metadata: {metadata}
        User request: {message}
        Context: {context}

        Return JSON only:
        {{
          "name": "Project Name",
          "des": "Detailed project description",
          "requirements": ["req1", "req2"],
          "tables": [
            {{
              "id": "table1",
              "name": "table_name",
              "fields": [
                {{"name": "field_name", "type": "FIELD_TYPE"}}
              ]
            }}
          ]
        }}
        """
        logger.info(f"[Final Project Prompt]\n{prompt}")

        response = self.llm.chat.completions.create(
            model="gpt-4",
            messages=[{"role": "system", "content": "Respond only with valid JSON."},
                      {"role": "user", "content": prompt}],
            max_tokens=1200,
            temperature=0.2,
        )
        project_json = response.choices[0].message.content.strip()
        logger.info("[Generate] Final project JSON received")

        try:
            return json.loads(project_json)
        except json.JSONDecodeError:
            logger.warning("[Generate] Failed to parse JSON, returning raw string")
            return {"raw": project_json}
