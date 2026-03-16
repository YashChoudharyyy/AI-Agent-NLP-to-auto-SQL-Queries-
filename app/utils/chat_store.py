from pymongo import MongoClient
from datetime import datetime
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Require MongoDB Atlas URI
MONGO_URI = os.getenv("MONGO_URI")
if not MONGO_URI:
    raise ValueError("❌ MONGO_URI is not set in your .env file.")

class ChatStore:
    def __init__(self, db_name="chatgpt_memory"):
        self.client = MongoClient(MONGO_URI)
        self.db = self.client[db_name]
        self.sessions = self.db.chat_sessions
        self.messages = self.db.chat_messages

    def create_session(self, title="Untitled Chat"):
        session = {
            "title": title,
            "created_at": datetime.utcnow()
        }
        result = self.sessions.insert_one(session)
        return str(result.inserted_id)

    def list_sessions(self):
        sessions = self.sessions.find().sort("created_at", -1)
        return [
            {**s, "_id": str(s["_id"])}
            for s in sessions
        ]

    def save_message(self, chat_id, sender, message):
        self.messages.insert_one({
            "chat_id": chat_id,
            "sender": sender,
            "message": message,
            "timestamp": datetime.utcnow()
        })

    def get_messages(self, chat_id, limit=20):
        results = self.messages.find({"chat_id": chat_id}).sort("timestamp", -1).limit(limit)
        messages = []
        for m in results:
            m["_id"] = str(m["_id"])
            messages.append(m)
        return messages[::-1]