# Document Generation Agent Integration

## Overview

Your AI agent system now includes a powerful document generation capability that can create structured documents in JSON format. This integration allows users to request document creation through natural language, and the system will automatically generate professional documents.

## Features

### 🎯 **Automatic Detection**
- The system automatically detects when users want to create documents
- Keywords like "create", "generate", "make", "draft", "write", "prepare" trigger document generation
- Supports both legal and general document types

### 📄 **Document Types**

#### Type 1: Legal Documents
- **Trigger**: Messages containing legal keywords (legal, contract, agreement, law)
- **Output**: Professional legal documents with proper formatting
- **Features**: 
  - Formal titles
  - Complete legal language
  - Ready-to-sign formatting
  - Placeholder text for missing details

#### Type 2: General Documents
- **Trigger**: Any other document creation request
- **Output**: Structured documents in various formats
- **Features**: 
  - Project proposals
  - Business plans
  - Technical documentation
  - Reports and summaries

### 🏗️ **JSON Structure Format**
All documents are generated using a standardized JSON structure that includes:

```json
[
  {
    "type": "heading",
    "data": {
      "level": 1,
      "delta": [{"insert": "Document Title"}]
    }
  },
  {
    "type": "paragraph",
    "data": {
      "delta": [{"insert": "Document content goes here..."}]
    }
  },
  {
    "type": "bulleted_list",
    "data": {
      "delta": [{"insert": "• List item 1"}]
    }
  }
]
```

## How to Use

### 1. **Through Chat Interface**
Simply ask for document creation in natural language:

**Examples:**
- "Create a project proposal for a mobile app"
- "Generate a non-disclosure agreement"
- "Make a business plan for a startup"
- "Draft a contract for software development"

### 2. **Direct API Endpoint**
Use the dedicated endpoint for direct document generation:

```bash
POST /generate-document
Content-Type: application/json

{
  "question": "Create a project plan for building a website",
  "type": 2
}
```

### 3. **Response Format**
The system returns documents in this format:

```json
{
  "document": "[{...document content...}]",
  "type": 2
}
```

## Technical Implementation

### **Agent Architecture**
- **DocumentGenerationAgent**: Handles document creation requests
- **Priority**: Document agent runs before GPT agent for document requests
- **Integration**: Seamlessly integrated with existing chat system

### **File Structure**
```
app/
├── agents/
│   ├── document_generation_agent.py    # New document agent
│   ├── Router.py                       # Updated to include document agent
│   └── base_agent.py                   # Base agent interface
├── api/routes/
│   └── chat.py                         # Updated with document endpoint
└── main.py                             # Updated with document agent
```

### **Frontend Enhancements**
- **JSON Detection**: Automatically detects and formats JSON responses
- **Syntax Highlighting**: JSON documents are displayed with proper formatting
- **Instant Display**: No more typing animations for document responses

## Testing

### **Test Script**
Run the included test script to verify functionality:

```bash
python test_document_generation.py
```

### **Manual Testing**
1. Start your FastAPI backend
2. Send document creation requests through your Flutter app
3. Check that responses appear as formatted JSON
4. Verify document structure and content

## Example Usage Scenarios

### **Scenario 1: Legal Document**
**User Input**: "Create a non-disclosure agreement for a software company"

**System Response**: JSON-formatted NDA with:
- Title and parties section
- Confidentiality clauses
- Term and termination
- Legal boilerplate

### **Scenario 2: Project Proposal**
**User Input**: "Generate a project proposal for a mobile app development"

**System Response**: JSON-formatted proposal with:
- Project overview
- Technical requirements
- Timeline and milestones
- Budget estimates

### **Scenario 3: Business Plan**
**User Input**: "Make a business plan for a tech startup"

**System Response**: JSON-formatted business plan with:
- Executive summary
- Market analysis
- Financial projections
- Implementation strategy

## Configuration

### **Environment Variables**
Ensure your `.env` file contains:
```
OPENAI_API_KEY=your_openai_api_key_here
```

### **Model Settings**
- **Model**: GPT-4 (configurable)
- **Max Tokens**: 1200 (optimized for document length)
- **Temperature**: 0.3 (balanced creativity and consistency)

## Troubleshooting

### **Common Issues**

1. **404 Errors**: Ensure backend is running on port 8000
2. **JSON Parsing Errors**: Check OpenAI API key and quota
3. **Empty Responses**: Verify document type detection is working

### **Debug Steps**
1. Check backend logs for agent selection
2. Verify document agent is in the agent list
3. Test direct API endpoint
4. Check Flutter app console for errors

## Future Enhancements

### **Planned Features**
- Document templates and customization
- Export to various formats (PDF, Word, etc.)
- Document versioning and history
- Multi-language support
- Industry-specific document types

### **Integration Opportunities**
- Database storage for generated documents
- Document collaboration features
- Approval workflows
- Integration with external document systems

## Support

For issues or questions about the document generation system:
1. Check the backend logs for detailed error messages
2. Verify all dependencies are installed
3. Test with the provided test script
4. Review the agent routing logic

---

**Note**: This document generation system is designed to work alongside your existing AI agent infrastructure, providing a seamless experience for users who need structured document creation capabilities.
