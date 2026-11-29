# -*- coding: utf-8 -*-
"""Verified SQL RAG: Store and retrieve human-verified SQL examples."""
from typing import Dict, List, Optional

from ...embeddings.local_embedder import LocalEmbedder
from ...db.session import get_db_connection


VERIFIED_SQL_TABLE = "verified_sql"
_embedder: LocalEmbedder = None


def _get_embedder() -> LocalEmbedder:
    global _embedder
    if _embedder is None:
        _embedder = LocalEmbedder()
    return _embedder


def add_verified_sql(
    question: str,
    sql: str,
    tags: List[str],
    verified_by: str = "human"
) -> bool:
    """
    Add a verified SQL to the RAG store.
    Call this when human confirms a generated SQL is correct (EX=1).
    """
    try:
        embedder = _get_embedder()
        embedding = embedder.generate_embedding(question)

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(
            f"""
            INSERT INTO {VERIFIED_SQL_TABLE} (question, sql, tags, verified_by, embedding)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (question, sql, tags, verified_by, embedding)
        )
        conn.commit()
        cur.close()
        conn.close()
        return True
    except Exception as e:
        print(f"[VerifiedSQL] Error adding: {e}")
        return False


def retrieve_verified_sql(question: str, top_k: int = 3, tag_filter: Optional[List[str]] = None) -> List[Dict]:
    """
    Retrieve verified SQL examples similar to the question.
    Used as dynamic few-shots in prompt.
    """
    try:
        embedder = _get_embedder()
        embedding = embedder.generate_embedding(question)

        conn = get_db_connection()
        cur = conn.cursor()

        tag_clause = ""
        params = [embedding, top_k]
        if tag_filter:
            tag_clause = "AND tags && %s::text[]"
            params.insert(1, tag_filter)

        cur.execute(
            f"""
            SELECT question, sql, tags, verified_by, verified_at,
                   (1 - (embedding <=> %s::vector)) AS similarity
            FROM {VERIFIED_SQL_TABLE}
            WHERE 1=1 {tag_clause}
            ORDER BY similarity DESC
            LIMIT %s
            """,
            params
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()

        return [
            {
                "question": r[0],
                "sql": r[1],
                "tags": r[2],
                "verified_by": r[3],
                "verified_at": r[4],
                "similarity": float(r[5])
            }
            for r in rows
        ]
    except Exception as e:
        print(f"[VerifiedSQL] Error retrieving: {e}")
        return []


def build_verified_few_shots(question: str, max_shots: int = 3) -> str:
    """Build few-shots text from verified SQL RAG."""
    verified = retrieve_verified_sql(question, top_k=max_shots)
    if not verified:
        return ""

    lines = ["\n--- VÍ DỤ SQL ĐÃ XÁC MINH (từ kho verified) ---"]
    for i, v in enumerate(verified, 1):
        lines.append(f"VdV{i}: \"{v['question']}\" (similarity: {v['similarity']:.2f})")
        lines.append(f"```sql\n{v['sql']}\n```")
    lines.append("--- HẾT VÍ DỤ XÁC MINH ---\n")
    return "\n".join(lines)