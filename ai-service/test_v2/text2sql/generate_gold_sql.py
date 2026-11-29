#!/usr/bin/env python3
"""
Generate gold SQL for all single-table questions in db_only_questions.json
Uses the production pipeline (generate_personal_rows) to get the SQL.
Run this ONCE to populate gold_sql field, then use for EM/Semantic EM evaluation.
Handles rate limits with exponential backoff and multiple API keys.
"""

import os
import sys
import json
import time
import random
from pathlib import Path

# Add project root to path
AI_SERVICE_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(AI_SERVICE_ROOT))

from dotenv import load_dotenv
load_dotenv(AI_SERVICE_ROOT / ".env")

from src.sql.executor import generate_personal_rows
from google import genai
from google.genai import types

# Test user
TEST_UID = "35337165-e0d0-4dd1-9c67-cc48180363af"

# Load all 7 API keys
def load_api_keys():
    keys = []
    for i in range(7):
        key = os.getenv(f"GEMINI_API_KEY_{i}") or os.getenv("GEMINI_API_KEY")
        if key and key != f"your_gemini_api_key_{i}_here" and key != "your_gemini_api_key_here":
            keys.append(key)
    return keys

API_KEYS = load_api_keys()
if not API_KEYS:
    raise RuntimeError("No GEMINI_API_KEY found")

# Model configs
SQL_MODEL = os.getenv("GEMINI_MODEL_SQL", "gemini-3.5-flash-lite")
ANS_MODEL = os.getenv("GEMINI_MODEL_ANS", "gemini-3.5-flash-lite")
sql_config = types.GenerateContentConfig(temperature=0.0, max_output_tokens=4096)
ans_config = types.GenerateContentConfig(temperature=0.2, max_output_tokens=8192)

class KeyManager:
    def __init__(self, keys):
        self.clients = [genai.Client(api_key=k) for k in keys]
        self.key_index = 0

    def get_client(self):
        client = self.clients[self.key_index]
        self.key_index = (self.key_index + 1) % len(self.clients)
        return client

key_manager = KeyManager(API_KEYS)

def llm_complete_with_retry(system_content: str, user_content: str, tag: str = "sql", max_retries: int = 10) -> str:
    """Single LLM call with exponential backoff on 429."""
    model = SQL_MODEL if "sql" in tag.lower() else ANS_MODEL
    config = sql_config if "sql" in tag.lower() else ans_config
    combined = f"{system_content}\n\n{user_content}"

    for attempt in range(max_retries):
        client = key_manager.get_client()
        try:
            res = client.models.generate_content(
                model=model,
                contents=combined,
                config=config
            )
            return (res.text or "").strip()
        except Exception as e:
            err_str = str(e)
            if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "quota" in err_str.lower():
                wait_time = min(2 ** attempt + random.uniform(0, 1), 60)
                print(f"  Rate limited (attempt {attempt+1}), waiting {wait_time:.1f}s...")
                time.sleep(wait_time)
                continue
            raise
    raise RuntimeError(f"Max retries exceeded for tag={tag}")

def load_questions():
    """Load all DB_ONLY questions from dataset."""
    QS_FILE = Path(__file__).resolve().parent / "dataset" / "db_only_questions.json"
    data = json.loads(QS_FILE.read_text(encoding="utf-8"))
    questions = []
    for table_info in data["tables"]:
        for q in table_info["questions"]:
            if q["expected_route"] == "DB_ONLY":
                questions.append(q)
    return questions

def llm_complete(system_content: str, user_content: str, tag: str = "sql") -> str:
    """Wrapper for generate_personal_rows."""
    return llm_complete_with_retry(system_content, user_content, tag)

def generate_sql_for_question(question: str, user_id: str) -> str:
    """Generate SQL using production pipeline."""
    rows, sql = generate_personal_rows(llm_complete, question, user_id)
    return sql

def main():
    questions = load_questions()
    print(f"Processing {len(questions)} single-table questions...")

    QS_FILE = Path(__file__).resolve().parent / "dataset" / "db_only_questions.json"
    data = json.loads(QS_FILE.read_text(encoding="utf-8"))

    updated_count = 0
    for table_info in data["tables"]:
        for q in table_info["questions"]:
            if q["expected_route"] == "DB_ONLY" and not q.get("gold_sql"):
                try:
                    print(f"Generating gold SQL for {q['id']}...")
                    sql = generate_sql_for_question(q["question"], TEST_UID)
                    q["gold_sql"] = sql
                    updated_count += 1
                    print(f"  SQL: {sql[:100]}...")
                except Exception as e:
                    print(f"  ERROR: {e}")
                    q["gold_sql"] = f"ERROR: {e}"

    # Save updated dataset
    data["meta"]["tong_so_cau"] = len([q for t in data["tables"] for q in t["questions"] if q["expected_route"] == "DB_ONLY"])
    data["meta"]["gold_sql_note"] = "Gold SQL generated for all DB_ONLY questions using production pipeline (generate_personal_rows). Original: gold_sql chi co cho 20 cau lien bang."

    QS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nDone! Updated {updated_count} questions with gold SQL.")
    print(f"Saved to: {QS_FILE}")

if __name__ == "__main__":
    main()