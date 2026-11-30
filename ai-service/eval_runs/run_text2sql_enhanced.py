#!/usr/bin/env python3
"""Eval script for Text-to-SQL with Semantic Layer enabled."""
import os
import sys
import json
import argparse
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

# Enable semantic layer before importing executor
os.environ["USE_ENHANCED_PROMPT"] = "1"

from src.sql.executor import generate_personal_rows, USE_ENHANCED_PROMPT
from src.db.session import get_hrm_connection


def load_dataset(path: str) -> list:
    """Load test dataset and flatten all questions from table-based structure."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Dataset is dict with 'tables' list, each table has 'questions' list
    questions = []
    if isinstance(data, dict) and 'tables' in data:
        for table in data['tables']:
            for q in table.get('questions', []):
                q['source_table'] = table.get('table')
                questions.append(q)
        # Also include multi_table_questions
        for q in data.get('multi_table_questions', []):
            q['source_table'] = 'multi'
            questions.append(q)
    elif isinstance(data, list):
        questions = data
    else:
        questions = []

    return questions


def run_eval(dataset_path: str, limit: int = None, user_id: str = None):
    """Run Text-to-SQL eval with enhanced prompt."""
    # Import LLM client
    from google import genai
    from google.genai import types

    # Load dataset
    dataset = load_dataset(dataset_path)
    if limit:
        dataset = dataset[:limit]

    # Get test user_id from DB if not provided
    if user_id is None:
        conn = get_hrm_connection()
        cur = conn.cursor()
        cur.execute("SELECT user_id FROM users WHERE is_active = TRUE LIMIT 1;")
        row = cur.fetchone()
        cur.close()
        conn.close()
        if row:
            user_id = str(row[0])
        else:
            print("No active users found in DB")
            return

    print(f"Using user_id: {user_id}")
    print(f"Enhanced prompt: {USE_ENHANCED_PROMPT}")
    print(f"Dataset: {len(dataset)} questions")

    # Initialize Gemini clients with key rotation (like chat_service)
    api_keys = []
    for i in range(7):
        key = os.getenv(f"GEMINI_API_KEY_{i}")
        if key and key != f"your_gemini_api_key_{i}_here":
            api_keys.append(key)
    if not api_keys:
        single_key = os.getenv("GEMINI_API_KEY")
        if single_key and single_key != "your_gemini_api_key_here":
            api_keys = [single_key] * 7
    if not api_keys:
        print("No GEMINI_API_KEY found")
        return

    clients = [genai.Client(api_key=k) for k in api_keys]
    key_index = 0

    def llm_complete(system: str, user: str, tag: str, model: str = None) -> str:
        nonlocal key_index
        # Try each key until one works
        for attempt in range(len(clients)):
            try:
                response = clients[key_index].models.generate_content(
                    model=model or "gemini-3.5-flash-lite",
                    contents=user,
                    config=types.GenerateContentConfig(system_instruction=system)
                )
                return response.text or ""
            except Exception as e:
                if "429" in str(e) or "quota" in str(e).lower():
                    print(f"  Key {key_index} quota exhausted, rotating...")
                    key_index = (key_index + 1) % len(clients)
                    continue
                raise
        raise RuntimeError("All API keys exhausted")

    results = []
    for i, item in enumerate(dataset):
        question = item.get("question") or item.get("query")
        gold_sql = item.get("sql") or item.get("gold_sql")

        print(f"\n[{i+1}/{len(dataset)}] {question[:80]}...")

        try:
            rows, generated_sql = generate_personal_rows(llm_complete, question, user_id)
            exec_ok = True
            exec_error = None
        except Exception as e:
            rows = []
            generated_sql = ""
            exec_ok = False
            exec_error = str(e)

        # Compare with gold if available
        match = False
        if gold_sql:
            # Normalize both SQLs for comparison
            import re
            def norm(sql):
                return re.sub(r'\s+', ' ', sql.strip().rstrip(';').lower())
            match = norm(generated_sql) == norm(gold_sql)

        result = {
            "question": question,
            "gold_sql": gold_sql,
            "generated_sql": generated_sql,
            "exec_ok": exec_ok,
            "exec_error": exec_error,
            "row_count": len(rows),
            "match_gold": match
        }
        results.append(result)

        status = "✓" if exec_ok and (not gold_sql or match) else "✗"
        print(f"  {status} exec_ok={exec_ok} match={match} rows={len(rows)}")
        if exec_error:
            print(f"  Error: {exec_error[:100]}")
        if generated_sql:
            print(f"  SQL: {generated_sql[:120]}...")

    # Summary
    total = len(results)
    exec_ok = sum(1 for r in results if r["exec_ok"])
    match_gold = sum(1 for r in results if r["match_gold"])
    print(f"\n{'='*50}")
    print(f"SUMMARY: {total} questions")
    print(f"  Execution OK: {exec_ok}/{total} ({exec_ok/total*100:.1f}%)")
    print(f"  Match Gold:   {match_gold}/{total} ({match_gold/total*100:.1f}%)")

    return results


def main():
    parser = argparse.ArgumentParser(description="Text-to-SQL eval with Semantic Layer")
    parser.add_argument("--dataset", default="ai-service/test_v2/text2sql/dataset/db_only_questions.json",
                        help="Path to test dataset JSON")
    parser.add_argument("--limit", type=int, help="Limit number of questions")
    parser.add_argument("--user-id", help="Specific user_id to test with")
    parser.add_argument("--output", help="Save results to JSON file")
    args = parser.parse_args()

    results = run_eval(args.dataset, args.limit, args.user_id)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print(f"\nResults saved to {args.output}")


if __name__ == "__main__":
    main()