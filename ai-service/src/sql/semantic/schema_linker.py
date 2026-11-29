# -*- coding: utf-8 -*-
"""Schema Linking: Hybrid keyword filter + embedding rerank."""
import math
from typing import Dict, List, Set, Tuple

from ..schema_registry import TABLES, ALLOWED_TABLES, GLOBAL_TABLES
from ...embeddings.local_embedder import LocalEmbedder
from ...utils.text import fold_case

# Keyword -> table mapping for fast pre-filtering
_KEYWORD_TABLE_MAP: Dict[str, Set[str]] = {
    # Leave
    "phep": {"leave_requests", "monthly_timesheets"},
    "nghi": {"leave_requests", "monthly_timesheets", "attendances"},
    "don nghi": {"leave_requests"},
    "phep nam": {"leave_requests", "monthly_timesheets"},
    "phep thang": {"monthly_timesheets"},
    "phep khong luong": {"monthly_timesheets", "leave_requests"},
    "cho duyet": {"leave_requests"},
    "tu choi": {"leave_requests"},

    # Attendance
    "cham cong": {"attendances", "monthly_timesheets"},
    "di muon": {"attendances", "monthly_timesheets"},
    "ve som": {"attendances", "monthly_timesheets"},
    "vang mat": {"attendances", "monthly_timesheets"},
    "nghi khong phep": {"attendances"},
    "lich su cham cong": {"attendances"},
    "hom nay": {"attendances"},

    # Overtime
    "tang ca": {"overtime_records", "monthly_timesheets"},
    "ot": {"overtime_records", "monthly_timesheets"},
    "ot dem": {"overtime_records"},
    "ot cuoi tuan": {"overtime_records"},
    "ot ngay le": {"overtime_records"},

    # Payroll
    "luong": {"payrolls", "salaries"},
    "phieu luong": {"payrolls"},
    "thuc linh": {"payrolls"},
    "khau tru": {"payrolls"},
    "bao hiem": {"payrolls"},
    "thue tncn": {"payrolls"},
    "ngan hang": {"user_bank_accounts"},
    "tai khoan": {"user_bank_accounts"},

    # Contract
    "hop dong": {"user_contracts"},
    "thu vie": {"user_contracts"},
    "khong thoi han": {"user_contracts"},
    "sap het han": {"user_contracts"},
    "tham nien": {"users"},

    # Profile
    "thong tin ca nhan": {"users", "departments", "jobs", "work_shifts", "user_profiles", "user_bank_accounts"},
    "phong ban": {"departments", "users"},
    "chuc danh": {"jobs", "users"},
    "ca lam": {"work_shifts", "users"},
    "truong phong": {"users", "jobs"},

    # Asset
    "tai san": {"asset_assignments", "assets", "asset_categories"},
    "yeu cau tai san": {"asset_requests", "asset_categories"},

    # IT
    "ticket": {"it_tickets"},
    "su co": {"it_tickets"},

    # Performance
    "danh gia": {"performance_reviews", "performance_scores"},
    "hieu suat": {"performance_reviews"},

    # Permission
    "quyen": {"user_permission_grants"},

    # Session
    "phien": {"user_sessions"},
    "dang nhap": {"user_sessions"},

    # Resignation
    "thoi viec": {"resignation_requests"},
    "nghi viec": {"resignation_requests"},

    # Holiday
    "ngay le": {"holidays"},
    "le": {"holidays"},
}

# Global table keywords - only include global tables when these are mentioned
_GLOBAL_TABLE_KEYWORDS = {
    "phong ban", "ten phong", "department",
    "chuc danh", "chuc vu", "title", "job",
    "ca lam", "shift", "lich lam", "truc",
    "truong phong", "sep", "quan ly",
    "ngay le", "holiday", "le",
    "loai tai san", "category", "danh muc",
}


_table_descriptions: Dict[str, str] = {}
_embedder: LocalEmbedder = None


def _get_embedder() -> LocalEmbedder:
    global _embedder
    if _embedder is None:
        _embedder = LocalEmbedder()
    return _embedder


def _build_table_descriptions() -> None:
    """Build text descriptions for each table from schema_registry."""
    global _table_descriptions
    if _table_descriptions:
        return

    for table, meta in TABLES.items():
        cols = ", ".join(meta["columns"])
        note = meta.get("note", "")
        scope = f"user_col={meta['user_col']}" if meta["user_col"] else "global"
        _table_descriptions[table] = f"Table {table} ({scope}): {cols}. {note}"


def _embed_text(text: str) -> List[float]:
    """Embed a single text using LocalEmbedder."""
    embedder = _get_embedder()
    return embedder.generate_embedding(text)


def _cosine_similarity(a: List[float], b: List[float]) -> float:
    """Cosine similarity between two vectors."""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def _keyword_filter_tables(question: str) -> Set[str]:
    """Fast keyword-based table filtering with Vietnamese diacritic normalization."""
    q_folded = fold_case(question).lower()
    matched_tables: Set[str] = set()
    matched_global_keywords = False

    for keyword, tables in _KEYWORD_TABLE_MAP.items():
        kw_folded = fold_case(keyword).lower()
        if kw_folded in q_folded:
            matched_tables.update(tables)
            if kw_folded in _GLOBAL_TABLE_KEYWORDS:
                matched_global_keywords = True

    if matched_global_keywords:
        matched_tables.update(GLOBAL_TABLES)

    return matched_tables


def _embedding_rerank_tables(question: str, candidate_tables: Set[str], top_k: int = 8) -> List[str]:
    """Rerank candidate tables by embedding similarity."""
    if not candidate_tables:
        return []

    _build_table_descriptions()
    q_emb = _embed_text(question)

    scored = []
    for table in candidate_tables:
        if table in _table_descriptions:
            t_emb = _embed_text(_table_descriptions[table])
            score = _cosine_similarity(q_emb, t_emb)
            scored.append((table, score))

    scored.sort(key=lambda x: x[1], reverse=True)
    return [t for t, _ in scored[:top_k]]


def link_schema(question: str, top_k: int = 8) -> Tuple[List[str], str]:
    """
    Hybrid Schema Linking: keyword filter -> embedding rerank.
    Returns (linked_table_list, linked_schema_text).
    """
    keyword_tables = _keyword_filter_tables(question)

    if not keyword_tables:
        keyword_tables = set(ALLOWED_TABLES)

    linked_tables = _embedding_rerank_tables(question, keyword_tables, top_k)

    linked_schema_lines = []
    for table in linked_tables:
        if table in TABLES:
            meta = TABLES[table]
            scope = f"user_col={meta['user_col']}" if meta["user_col"] else "global"
            linked_schema_lines.append(
                f"- {table} ({scope}): {', '.join(meta['columns'])}. {meta['note']}"
            )

    return linked_tables, "\n".join(linked_schema_lines)