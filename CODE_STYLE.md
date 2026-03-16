# 🧠 AI Agents – Code Style & Best Practices Guide

To maintain a clean, scalable, and professional codebase, all contributors **must follow these coding standards**.

🚫 PRs that violate this guide **will not be accepted**.

---

## 🐍 Python Code Conventions

### ✅ Variable Naming
- Use `snake_case` for variables and function names
  ```python
  user_name = "Yash"
  def fetch_user_data(): ...


## Use ALL_CAPS for constants

DEFAULT_LIMIT = 5

## ✅ Class Naming: Use PascalCase for classes

class ChatAgent: ...

## ✅ File & Module Naming: All file names in snake_case
✅ chat_agent.py
❌ ChatAgent.py

##🔧 Function Guidelines: 
    Each function should be max 50 lines if possible 
    Add docstrings
    Avoid deep nesting: refactor logic if more than 3 levels

    def fetch_data_from_db(db_url: str) -> dict:
    """
    Connects to the DB and returns all active records.
    """
    ...

## 🧪 Testing
    All new features must include unit tests in /tests/
    Use pytest format:

    def test_addition():
    assert add(1, 2) == 3


## 🌐 API Guidelines (FastAPI)
    Use routers (/api/routes/)
    Prefix endpoints with functional area (/chat, /knowledge, etc.)
    Return structured JSON:

{
  "status": "success",
  "data": { ... }
}


## Folder & Imports
    Use absolute imports within modules
    No circular imports — restructure if needed

    from app.agents.base_agent import ChatAgent

## 📄 Comments & Readability
    Use comments for why, not just what
    Limit inline comments to what's necessary
    Keep line length to max 100 characters

## ✅ Recommended Tools
    Enforce style with:

    Black (auto formatter)
    isort (import sorter)
    flake8 (linter)
    pylint (static analysis)

    🛠️ Add .pre-commit-config.yaml to automate this.

## 🛡️ Pull Request Requirements
    Code follows this guide
    Meaningful commit messages (feat:, fix:, refactor:, etc.)
    All tests pass
    Linting/formatting check (CI-ready)

## 🧾 Optional .editorconfig
    To enforce consistency across editors:

    root = true

    [*]
    indent_style = space
    indent_size = 4
    charset = utf-8
    end_of_line = lf
    insert_final_newline = true
    trim_trailing_whitespace = true

