#!/usr/bin/env python3
"""
Test script for project document generation functionality
"""

import requests
import json

def test_project_generation():
    """Test the project document generation endpoint"""
    
    # Test 1: Basic project generation
    print("🧪 Testing basic project generation...")
    response = requests.post(
        "http://localhost:8000/generate-document",
        json={
            "project_description": "Develop a mobile app for tracking daily fitness activities with calorie counting and workout planning",
            "project_type": "basic",
            "workspace": "Software Development",
            "attachments": ["Requirements.pdf", "Design_Mockups.pdf"]
        }
    )
    
    if response.status_code == 200:
        result = response.json()
        print("✅ Basic project document generated successfully!")
        print(f"📄 Project type: {result.get('project_type')}")
        print(f"🏢 Workspace: {result.get('workspace')}")
        print(f"📝 Document preview: {result.get('document', '')[:200]}...")
    else:
        print(f"❌ Error: {response.status_code} - {response.text}")
    
    print("\n" + "="*50 + "\n")
    
    # Test 2: Scrum project generation
    print("🧪 Testing Scrum project generation...")
    response = requests.post(
        "http://localhost:8000/generate-document",
        json={
            "project_description": "Build an e-commerce platform with user authentication, product catalog, shopping cart, and payment processing",
            "project_type": "scrum",
            "workspace": "Software Development",
            "attachments": ["User_Stories.pdf", "Technical_Specs.pdf"]
        }
    )
    
    if response.status_code == 200:
        result = response.json()
        print("✅ Scrum project document generated successfully!")
        print(f"📄 Project type: {result.get('project_type')}")
        print(f"🏢 Workspace: {result.get('workspace')}")
        print(f"📝 Document preview: {result.get('document', '')[:200]}...")
    else:
        print(f"❌ Error: {response.status_code} - {response.text}")
    
    print("\n" + "="*50 + "\n")
    
    # Test 3: Business solution project generation
    print("🧪 Testing business solution project generation...")
    response = requests.post(
        "http://localhost:8000/generate-document",
        json={
            "project_description": "Implement a customer relationship management system to improve sales tracking and customer service",
            "project_type": "business",
            "workspace": "Healthcare Services",
            "attachments": ["Business_Requirements.pdf", "ROI_Analysis.pdf"]
        }
    )
    
    if response.status_code == 200:
        result = response.json()
        print("✅ Business solution document generated successfully!")
        print(f"📄 Project type: {result.get('project_type')}")
        print(f"🏢 Workspace: {result.get('workspace')}")
        print(f"📝 Document preview: {result.get('document', '')[:200]}...")
    else:
        print(f"❌ Error: {response.status_code} - {response.text}")

if __name__ == "__main__":
    print("🚀 Starting project document generation tests...")
    print("Make sure your FastAPI backend is running on http://localhost:8000")
    print("="*50)
    
    try:
        test_project_generation()
        print("\n🎉 All tests completed!")
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to backend. Make sure it's running on http://localhost:8000")
    except Exception as e:
        print(f"❌ Test failed with error: {str(e)}")
