#!/usr/bin/env python3
"""Seed verified_sql table from gold SQL eval results."""
import os
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from src.sql.semantic import add_verified_sql, load_concepts


def seed_from_gold_files():
    """Seed verified_sql from gold_questions.json + gold_query_results.json."""
    # Load gold questions (relative to script location)
    base = Path(__file__).parent
    gold_questions_path = base / "gold_questions.json"
    gold_results_path = base / "gold_query_results.json"

    if not gold_questions_path.exists() or not gold_results_path.exists():
        print(f"Missing gold files: {gold_questions_path} or {gold_results_path}")
        return

    with open(gold_questions_path, "r", encoding="utf-8") as f:
        gold_questions = json.load(f)

    with open(gold_results_path, "r", encoding="utf-8") as f:
        gold_results = json.load(f)

    # Build question -> (sql, tags) map
    # gold_results is list of {question_id, gold_sql, ...}
    sql_map = {}
    for r in gold_results:
        qid = r.get("question_id")
        sql = r.get("gold_sql")  # field is gold_sql in gold_query_results.json
        if qid and sql:
            sql_map[qid] = sql

    # Tag mapping from concept dictionary
    concepts = load_concepts().get("concepts", {})
    concept_tags = {name: meta.get("tags", []) for name, meta in concepts.items()}

    added = 0
    skipped = 0

    for q in gold_questions:
        # gold_questions format: [id, question, gold_sql, answer, check_type]
        if not isinstance(q, list) or len(q) < 2:
            continue
        qid = q[0]
        question = q[1]
        if not qid or not question:
            continue

        sql = sql_map.get(qid)
        if not sql:
            skipped += 1
            continue

        # Infer tags from question keywords
        tags = []
        q_lower = question.lower()
        for concept_name, ctags in concept_tags.items():
            if concept_name in q_lower:
                tags.extend(ctags)
        # Deduplicate
        tags = list(set(tags)) or ["gold"]

        success = add_verified_sql(question, sql, tags, verified_by="gold_eval")
        if success:
            added += 1
            print(f"Added: {question[:60]}... (tags: {tags})")
        else:
            skipped += 1

    print(f"\nDone: {added} added, {skipped} skipped")


def seed_from_answer_comparison():
    """Seed from answer_comparison_v2.json which has question+sql pairs."""
    path = Path(__file__).parent / "answer_comparison_v2.json"
    if not path.exists():
        print(f"Missing: {path}")
        return

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    concepts = load_concepts().get("concepts", {})
    concept_tags = {name: meta.get("tags", []) for name, meta in concepts.items()}

    added = 0
    for item in data:
        question = item.get("question")
        sql = item.get("gold_sql") or item.get("sql")
        if not question or not sql:
            continue

        tags = []
        q_lower = question.lower()
        for concept_name, ctags in concept_tags.items():
            if concept_name in q_lower:
                tags.extend(ctags)
        tags = list(set(tags)) or ["gold"]

        success = add_verified_sql(question, sql, tags, verified_by="gold_eval")
        if success:
            added += 1
            print(f"Added: {question[:60]}...")

    print(f"\nDone: {added} added from answer_comparison")


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Seed verified_sql table")
    parser.add_argument("--source", choices=["gold", "comparison"], default="gold",
                        help="Source of verified SQL")
    args = parser.parse_args()

    if args.source == "gold":
        seed_from_gold_files()
    else:
        seed_from_answer_comparison()


if __name__ == "__main__":
    main()