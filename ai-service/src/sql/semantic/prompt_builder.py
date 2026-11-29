# -*- coding: utf-8 -*-
"""Enhanced Text-to-SQL prompt builder with semantic layer features."""
from typing import List

from .concept_dict import find_relevant_concepts
from .schema_linker import link_schema
from .verified_sql import build_verified_few_shots

# Imported inside function to avoid circular import with text2sql
TEXT2SQL_SYSTEM = None
FEW_SHOTS = None


def _get_text2sql_constants():
    global TEXT2SQL_SYSTEM, FEW_SHOTS
    if TEXT2SQL_SYSTEM is None or FEW_SHOTS is None:
        from ..text2sql import TEXT2SQL_SYSTEM as SYS, FEW_SHOTS as FS
        TEXT2SQL_SYSTEM = SYS
        FEW_SHOTS = FS
    return TEXT2SQL_SYSTEM, FEW_SHOTS


def build_concept_hints(question: str, max_concepts: int = 3) -> str:
    """Build concept hints text for injection into prompt."""
    relevant = find_relevant_concepts(question, top_k=max_concepts)
    if not relevant:
        return ""

    lines = ["\n--- GỢI Ý KHÁI NIỆM NGHIỆP VỤ (tham khảo, không bắt buộc) ---"]
    for c in relevant:
        lines.append(f"- {c['name']}: {c.get('description', '')}")
        if "formula" in c:
            lines.append(f"  Công thức tham khảo: {c['formula']}")
        if "metrics" in c:
            lines.append(f"  Chỉ số: {c['metrics']}")
    lines.append("--- HẾT GỢI Ý ---\n")
    return "\n".join(lines)


def build_enhanced_text2sql_prompt(question: str) -> str:
    """
    Enhanced prompt with:
    - Schema Linking (linked schema only)
    - Business Concept Hints
    - Verified SQL Few-shots (dynamic)
    - Original FEW_SHOTS (static, as fallback)
    """
    TEXT2SQL_SYSTEM, FEW_SHOTS = _get_text2sql_constants()

    # 1. Schema Linking
    linked_tables, linked_schema = link_schema(question, top_k=8)

    # 2. Concept hints
    concept_hints = build_concept_hints(question, max_concepts=3)

    # 3. Verified SQL few-shots
    verified_shots = build_verified_few_shots(question, max_shots=3)

    # 4. Build system prompt with linked schema
    system = TEXT2SQL_SYSTEM.replace("{SCHEMA}", linked_schema)

    # 5. Combine all parts
    parts = [system]
    if verified_shots:
        parts.append(verified_shots)
    if concept_hints:
        parts.append(concept_hints)
    parts.append(FEW_SHOTS)
    parts.append(f"Câu hỏi: {question}\n```sql")

    return "\n".join(parts)


# Re-export for convenience
from .concept_dict import load_concepts, get_concept, get_all_concept_names, get_concept_tags
from .schema_linker import link_schema
from .error_analyzer import analyze_db_error
from .verified_sql import add_verified_sql, retrieve_verified_sql, build_verified_few_shots