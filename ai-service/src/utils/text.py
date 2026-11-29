# -*- coding: utf-8 -*-
"""Shared text utilities for Vietnamese normalization."""
import unicodedata


def fold_case(text: str) -> str:
    """Normalize Vietnamese: remove diacritics, đ->d, keep case. Matches router.py."""
    return "".join(c for c in unicodedata.normalize("NFD", text or "")
                   if unicodedata.category(c) != "Mn").replace("Đ", "D").replace("đ", "d")