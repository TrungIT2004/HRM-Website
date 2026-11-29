# -*- coding: utf-8 -*-
"""Semantic Layer for Text-to-SQL: Concept Dictionary, Schema Linking, Error Analysis, Verified SQL RAG."""
from .concept_dict import load_concepts, get_concept, get_all_concept_names, get_concept_tags, find_relevant_concepts
from .schema_linker import link_schema
from .error_analyzer import analyze_db_error
from .verified_sql import add_verified_sql, retrieve_verified_sql, build_verified_few_shots
from .prompt_builder import build_enhanced_text2sql_prompt, build_concept_hints

__all__ = [
    "load_concepts", "get_concept", "get_all_concept_names", "get_concept_tags", "find_relevant_concepts",
    "link_schema", "analyze_db_error",
    "add_verified_sql", "retrieve_verified_sql", "build_verified_few_shots",
    "build_enhanced_text2sql_prompt", "build_concept_hints",
]