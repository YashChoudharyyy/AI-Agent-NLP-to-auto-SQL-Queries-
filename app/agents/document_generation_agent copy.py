from app.agents.base_agent import BaseAgent
from openai import OpenAI
import os
from dotenv import load_dotenv

load_dotenv()

class DocumentGenerationAgent(BaseAgent):
    """
    Agent responsible for generating legal documents and other structured content
    based on user requests.
    """
    
    def __init__(self, llm_client: OpenAI):
        self.llm = llm_client
        
    def can_handle(self, message: str) -> bool:
        """
        Determines if this agent can handle the message.
        Looks for keywords related to document creation, project creation, or legal documents.
        """
        message_lower = message.lower()
        document_keywords = [
            'create', 'generate', 'make', 'draft', 'write', 'prepare',
            'document', 'contract', 'agreement', 'legal', 'project',
            'template', 'form', 'letter', 'proposal', 'report'
        ]
        
        return any(keyword in message_lower for keyword in document_keywords)
    
    def handle(self, message: str, db_id: str = "", **kwargs) -> str:
        """
        Handles document generation requests.
        """
        try:
            # Determine document type based on message content
            message_lower = message.lower()
            
            # Type 1: Legal document generation
            if any(keyword in message_lower for keyword in ['legal', 'contract', 'agreement', 'law']):
                document_type = 1
            # Type 2: General document generation
            else:
                document_type = 2
                
            return self._generate_document(message, document_type)
            
        except Exception as e:
            return f"❌ Error generating document: {str(e)}"
    
    def _generate_document(self, question: str, document_type: int) -> str:
        """
        Generates a document based on the question and type.
        """
        if document_type == 1:
            # Legal document prompt
            prompt = f"""You are a PlumoAI professional legal document assistant. Based on the user's input below, generate a complete, professional legal document. The document should include:
- A formal title
- Clear and complete legal language  
- Proper formatting, ready to be signed
- Replace missing details with placeholders (e.g., [Party Name], [Date], etc.)

User's request: {question}

Generate response using the following JSON structure format. Format should be:
[
  # Array of content blocks
  # Block types include:
  # - heading: {{ type, data: {{ level, delta }} }}
  # - paragraph: {{ type, data: {{ delta }} }}
  # - bulleted_list or numbered_list: {{ type, data: {{ delta }} }}
  # - todo_list: {{ type, data: {{ checked, delta }} }}
  # - divider: {{ type }}
  # - table: {{ type, children: [{{ type: table/cell,...}}, ...], data: {{ colsLen, rowsLen, colDefaultWidth, rowDefaultHeight, colMinimumWidth, colsHeight, ...(values only in number not in array)}} }}
  # - table/cell: {{ type, data: {{ rowPosition, colPosition }}, children: [{{type: paragraph/(anyblock)}}, ...] }}
  # Each text block uses delta, which is an array of insert objects (Quill format)
]

Use proper headings for each section and use paragraph blocks for clauses. Use simple delta arrays like: "delta": [ {{ "insert": "This Agreement is made between ..." }} ]

Only return the proper JSON starting from [ and ending at ] (use max 1200 output tokens) — no explanation."""
        else:
            # General document prompt
            prompt = f"""You are a PlumoAI assistant. Based on the user's input below, generate a response.

User's request: {question}

Generate response using the following JSON structure format. Format should be:
[
  # Array of content blocks
  # Block types include:
  # - heading: {{ type, data: {{ level, delta }} }}
  # - paragraph: {{ type, data: {{ delta }} }}
  # - bulleted_list or numbered_list: {{ type, data: {{ delta }} }}
  # - todo_list: {{ type, data: {{ checked, delta }} }}
  # - divider: {{ type }}
  # - table: {{ type, children: [{{ type: table/cell,...}}, ...], data: {{ colsLen, rowsLen, colDefaultWidth, rowDefaultHeight, colMinimumWidth, colsHeight, ...(values only in number not in array)}} }}
  # - table/cell: {{ type, data: {{ rowPosition, colPosition }}, children: [{{type: paragraph/(anyblock)}}, ...] }}
  # Each text block uses delta, which is an array of insert objects (Quill format)
]

Use proper headings for each section and use paragraph blocks for clauses. Use simple delta arrays like: "delta": [ {{ "insert": "This Agreement is made between ..." }} ]

Only return the proper JSON starting from [ and ending at ] (use max 1200 output tokens) — no explanation."""
        
        try:
            # Generate document using OpenAI
            response = self.llm.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": "You are a professional document generation assistant. Always respond with valid JSON in the specified format."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=1200,
                temperature=0.3
            )
            
            raw_document = response.choices[0].message.content.strip()
            
            # Ensure the response starts and ends with JSON brackets
            if not raw_document.startswith('['):
                raw_document = '[' + raw_document
            if not raw_document.endswith(']'):
                raw_document = raw_document + ']'
                
            return raw_document
            
        except Exception as e:
            return f"❌ Error generating document: {str(e)}"
