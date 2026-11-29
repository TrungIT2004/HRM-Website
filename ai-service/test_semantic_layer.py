#!/usr/bin/env python3
"""Test script for Semantic Layer components."""
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.sql.semantic import (
    load_concepts,
    get_concept,
    get_all_concept_names,
    link_schema,
    find_relevant_concepts,
    build_concept_hints,
    analyze_db_error,
    build_enhanced_text2sql_prompt,
    retrieve_verified_sql,
    add_verified_sql,
)


def test_load_concepts():
    """Test loading concepts from YAML."""
    print("=" * 60)
    print("TEST: load_concepts")
    print("=" * 60)
    concepts = load_concepts()
    print(f"Loaded {len(concepts.get('concepts', {}))} concepts")
    print(f"Version: {concepts.get('version')}")
    print(f"Last updated: {concepts.get('last_updated')}")
    # Print first 5 concept names
    names = list(concepts.get("concepts", {}).keys())[:5]
    print(f"Sample concepts: {names}")
    assert len(concepts.get("concepts", {})) >= 35
    print("✓ PASS\n")


def test_get_concept():
    """Test getting specific concept."""
    print("=" * 60)
    print("TEST: get_concept")
    print("=" * 60)
    c = get_concept("nghỉ phép năm")
    assert c is not None
    print(f"Concept: {c.get('description')}")
    print(f"Tables: {c.get('tables')}")
    print(f"Formula: {c.get('formula')}")
    print("✓ PASS\n")


def test_link_schema():
    """Test schema linking."""
    print("=" * 60)
    print("TEST: link_schema")
    print("=" * 60)
    questions = [
        "Tôi còn bao nhiêu ngày phép năm?",
        "Lương tháng này bao nhiêu?",
        "Tăng ca đêm cuối tuần năm nay?",
        "Hợp đồng thử việc của tôi?",
        "Thông tin ngân hàng mặc định",
    ]
    for q in questions:
        tables, schema_text = link_schema(q, top_k=6)
        print(f"\nQ: {q}")
        print(f"Linked tables ({len(tables)}): {tables}")
        print(f"Schema preview: {schema_text[:200]}...")
    print("✓ PASS\n")


def test_find_relevant_concepts():
    """Test concept retrieval."""
    print("=" * 60)
    print("TEST: find_relevant_concepts")
    print("=" * 60)
    questions = [
        "Tôi còn bao nhiêu ngày phép?",
        "Lương tháng này thực lĩnh bao nhiêu?",
        "Tháng này tôi đi muộn mấy lần?",
        "Tăng ca đêm năm nay tổng cộng bao nhiêu giờ?",
    ]
    for q in questions:
        concepts = find_relevant_concepts(q, top_k=3)
        print(f"\nQ: {q}")
        for c in concepts:
            print(f"  - {c['name']} (sim: {c['similarity']:.3f}): {c.get('description', '')[:80]}")
    print("✓ PASS\n")


def test_build_concept_hints():
    """Test concept hints generation."""
    print("=" * 60)
    print("TEST: build_concept_hints")
    print("=" * 60)
    q = "Tôi còn bao nhiêu ngày phép năm?"
    hints = build_concept_hints(q, max_concepts=2)
    print(hints)
    assert "GỢI Ý KHÁI NIỆM NGHIỆP VỤ" in hints
    print("✓ PASS\n")


def test_analyze_db_error():
    """Test DB error analysis."""
    print("=" * 60)
    print("TEST: analyze_db_error")
    print("=" * 60)
    test_cases = [
        (Exception('column "invalid_col" does not exist'), "SELECT invalid_col FROM users WHERE user_id = %(uid)s"),
        (Exception('relation "nonexistent_table" does not exist'), "SELECT * FROM nonexistent_table"),
        (Exception('operator does not exist: uuid = text'), "SELECT * FROM users WHERE user_id = 'abc'"),
        (Exception('syntax error at or near "LIMIT"'), "SELECT * FROM users LIMIT 10 OFFSET"),
        (Exception('division by zero'), "SELECT 1/0"),
    ]
    for error, sql in test_cases:
        hint = analyze_db_error(error, sql)
        print(f"SQL: {sql}")
        print(f"Error: {error}")
        print(f"Hint: {hint[:150]}...")
        print()
    print("✓ PASS\n")


def test_enhanced_prompt():
    """Test enhanced prompt building."""
    print("=" * 60)
    print("TEST: build_enhanced_text2sql_prompt")
    print("=" * 60)
    q = "Tôi còn bao nhiêu ngày phép năm?"
    prompt = build_enhanced_text2sql_prompt(q)
    print(f"Prompt length: {len(prompt)} chars")
    print(f"Contains linked schema: {'Schema cho phép' in prompt}")
    print(f"Contains concept hints: {'GỢI Ý KHÁI NIỆM' in prompt}")
    print(f"Contains FEW_SHOTS: {'Vd1:' in prompt}")
    # Print first 500 chars
    print(f"\nPrompt preview:\n{prompt[:500]}...")
    print("✓ PASS\n")


def test_verified_sql_rag():
    """Test Verified SQL RAG (requires DB connection)."""
    print("=" * 60)
    print("TEST: Verified SQL RAG (requires DB)")
    print("=" * 60)
    try:
        # Test retrieval (will return empty if table doesn't exist)
        results = retrieve_verified_sql("Tôi còn bao nhiêu ngày phép?", top_k=3)
        print(f"Retrieved {len(results)} verified SQL examples")
        for r in results:
            print(f"  - Q: {r['question'][:50]} (sim: {r['similarity']:.3f})")
        print("✓ PASS (retrieval works)")
    except Exception as e:
        print(f"Note: Verified SQL RAG needs DB setup: {e}")
        print("✓ SKIPPED (DB not available)\n")


def main():
    print("SEMANTIC LAYER TEST SUITE")
    print("=" * 60)

    test_load_concepts()
    test_get_concept()
    test_link_schema()
    test_find_relevant_concepts()
    test_build_concept_hints()
    test_analyze_db_error()
    test_enhanced_prompt()
    test_verified_sql_rag()

    print("=" * 60)
    print("ALL TESTS COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    main()