#!/usr/bin/env python3
"""
Test script for document generation functionality
"""

import requests
import json

def test_document_generation():
    """Test the document generation endpoint"""
    
    # Test 1: General document generation
    print("🧪 Testing general document generation...")
    response = requests.post(
        "http://localhost:8000/generate-document",
        json={
            "question": "Create a project proposal for a mobile app development project",
            "type": 2
        }
    )
    
    if response.status_code == 200:
        result = response.json()
        print("✅ General document generated successfully!")
        print(f"📄 Document type: {result.get('type')}")
        print(f"📝 Document preview: {result.get('document', '')[:200]}...")
    else:
        print(f"❌ Error: {response.status_code} - {response.text}")
    
    print("\n" + "="*50 + "\n")
    
    # Test 2: Legal document generation
    print("🧪 Testing legal document generation...")
    response = requests.post(
        "http://localhost:8000/generate-document",
        json={
            "question": "Create a non-disclosure agreement for a software company",
            "type": 1
        }
    )
    
    if response.status_code == 200:
        result = response.json()
        print("✅ Legal document generated successfully!")
        print(f"📄 Document type: {result.get('type')}")
        print(f"📝 Document preview: {result.get('document', '')[:200]}...")
    else:
        print(f"❌ Error: {response.status_code} - {response.text}")
    
    print("\n" + "="*50 + "\n")
    
    # Test 3: Chat endpoint (should also trigger document generation)
    print("🧪 Testing chat endpoint with document request...")
    response = requests.post(
        "http://localhost:8000/chat",
        json={
            "message": "Create a project plan for building a website",
            "db_id": "all",
            "chat_id": "test_chat",
            "model": "gpt-4"
        }
    )
    
    if response.status_code == 200:
        result = response.json()
        print("✅ Chat with document generation successful!")
        print(f"💬 Reply: {result.get('reply', '')[:200]}...")
    else:
        print(f"❌ Error: {response.status_code} - {response.text}")

if __name__ == "__main__":
    print("🚀 Starting document generation tests...")
    print("Make sure your FastAPI backend is running on http://localhost:8000")
    print("="*50)
    
    try:
        test_document_generation()
        print("\n🎉 All tests completed!")
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to backend. Make sure it's running on http://localhost:8000")
    except Exception as e:
        print(f"❌ Test failed with error: {str(e)}")
