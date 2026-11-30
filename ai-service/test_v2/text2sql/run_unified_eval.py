#!/usr/bin/env python3
"""
UNIFIED Text-to-SQL Evaluation Runner for HRM Chatbot
=======================================================

Single canonical test runner replacing all fragmented files.
Uses PRODUCTION PIPELINE: generate_personal_rows + ChatService._llm_complete
Measures SPIDER/BIRD standard metrics using Gemini 3.5 Flash Lite.

Metrics:
- EX (Execution Accuracy): Generated SQL executes & returns same rows as gold
- EM (Exact Match): Generated SQL matches gold SQL (normalized)
- Semantic EM: Logical equivalence (ignores aliases, column order, formatting)
- VALID_SQL_RATE: % of generated SQL passing validation
- F1 / Precision / Recall: Row-level comparison for multi-row results
- Latency: TTFT, total generation time, execution time
- TOKEN USAGE: Input tokens, output tokens, total tokens per question

Usage:
    python run_unified_eval.py --n 204 --model gemini-3.5-flash-lite --output results/
"""

import os
import sys
import json
import time
import re
import argparse
import threading
from pathlib import Path
from collections import defaultdict
from typing import List, Dict, Any, Optional, Tuple, Set, Callable
from dataclasses import dataclass, asdict, field
from datetime import date, datetime, timedelta
from decimal import Decimal
import html

# Fix Windows console encoding
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Add project root to path
# __file__ = C:\Users\ad\Desktop\HRM\ai-service\test_v2\text2sql\run_unified_eval.py
# parent.parent.parent = C:\Users\ad\Desktop\HRM\ai-service (ai-service root)
AI_SERVICE_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(AI_SERVICE_ROOT))

from dotenv import load_dotenv
# Load .env from ai-service directory (where the actual config is)
load_dotenv(AI_SERVICE_ROOT / ".env")

# Parse early args for USE_ENHANCED_PROMPT (must be set BEFORE importing executor)
parser_early = argparse.ArgumentParser(add_help=False)
parser_early.add_argument("--enhanced", action="store_true", default=True, help="Use enhanced prompt with semantic layer (default: True)")
parser_early.add_argument("--no-enhanced", dest="enhanced", action="store_false", help="Disable enhanced prompt (baseline)")
early_args, _ = parser_early.parse_known_args()

# Set USE_ENHANCED_PROMPT env var BEFORE importing executor
os.environ["USE_ENHANCED_PROMPT"] = "1" if early_args.enhanced else "0"

# Production pipeline imports
from src.sql.executor import validate_sql, run_hrm_query, generate_personal_rows
from src.sql.text2sql import build_text2sql_prompt, extract_sql
from src.sql.router import keyword_fallback, rewrite_and_route
from src.db.session import get_hrm_connection

# Google GenAI SDK
from google import genai
from google.genai import types

# =========================================================================
# CONFIGURATION
# =========================================================================

# Test user (Le Van C - EMP023) - matches expected answers in db_only_questions.json
TEST_UID = "35337165-e0d0-4dd1-9c67-cc48180363af"

# Questions file (with gold SQL for multi-table questions)
QS_FILE = Path(__file__).resolve().parent / "dataset" / "db_only_questions.json"

# Model configuration matching production ChatService
ROUTE_MODEL = os.getenv("GEMINI_MODEL_ROUTE", "gemini-3.1-flash-lite")
SQL_MODEL = os.getenv("GEMINI_MODEL_SQL", "gemini-3.5-flash-lite")
ANS_MODEL = os.getenv("GEMINI_MODEL_ANS", "gemini-3.5-flash-lite")

# RPM limits per task type from env (free tier defaults)
ROUTE_RPM = int(os.getenv("GEMINI_RPM_ROUTE", "30"))
SQL_RPM = int(os.getenv("GEMINI_RPM_SQL", "15"))
ANS_RPM = int(os.getenv("GEMINI_RPM_ANS", "15"))

# Daily limits from env
ROUTE_DAILY = int(os.getenv("GEMINI_DAILY_ROUTE", "14000"))
SQL_DAILY = int(os.getenv("GEMINI_DAILY_SQL", "500"))
ANS_DAILY = int(os.getenv("GEMINI_DAILY_ANS", "500"))

# PASS/FAIL thresholds
THRESHOLDS = {
    "ex": (">", 0.70),              # Execution Accuracy
    "em": (">", 0.50),              # Exact Match
    "semantic_em": (">", 0.60),     # Semantic Equivalence
    "valid_sql_rate": (">", 0.80),  # Valid SQL Rate
    "f1": (">", 0.60),              # Row-level F1
    "error_rate": ("<", 0.10),      # Error Rate (should be low)
    "non_empty": (">", 0.70),       # Non-empty Rate (for questions expecting data)
}

# =========================================================================
# DATA CLASSES
# =========================================================================

@dataclass
class Question:
    id: str
    question: str
    check_type: str
    expected_route: str
    gold_sql: Optional[str] = None
    tables: List[str] = field(default_factory=list)
    expected_answer: Optional[Dict] = None
    needs_columns: List[str] = field(default_factory=list)

@dataclass
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    calls: int = 0

@dataclass
class TimingMetrics:
    ttft_ms: float = 0.0          # Time to first token (estimated)
    generation_ms: float = 0.0     # Total LLM generation time
    validation_ms: float = 0.0     # SQL validation time
    execution_ms: float = 0.0      # SQL execution time
    total_ms: float = 0.0          # End-to-end

@dataclass
class EvalResult:
    question_id: str
    question: str
    check_type: str
    expected_route: str
    predicted_route: str
    route_ok: bool
    generated_sql: str
    gold_sql: Optional[str]
    sql_valid: bool
    validation_error: Optional[str]
    execution_ok: bool
    execution_error: Optional[str]
    generated_rows: List[Dict]
    gold_rows: List[Dict]
    row_count: int
    gold_row_count: int
    em: bool
    semantic_em: bool
    ex: bool
    precision: float
    recall: float
    f1: float
    timing: TimingMetrics
    token_usage: TokenUsage
    llm_answer: str = ""  # LLM-generated natural language answer for LLM Judge
    error: Optional[str] = None

@dataclass
class Summary:
    total: int
    by_check_type: Dict[str, Dict[str, int]]
    route_acc: float
    valid_sql_rate: float
    em: float
    semantic_em: float
    ex: float
    precision_avg: float
    recall_avg: float
    f1_avg: float
    latency_mean_ms: float
    ttft_mean_ms: float
    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int
    total_calls: int
    error_rate: float
    non_empty_rate: float
    pass_fail: Dict[str, str]
    key_usage: Dict[str, Dict[str, int]]

# =========================================================================
# TOKEN BUCKET FOR RATE LIMITING (matches production)
# =========================================================================

class TokenBucket:
    """Token bucket rate limiter for API key quota management.
    Matches production implementation in chat_service.py.
    """

    def __init__(self, rpm: int, cost_per_call: int = 6):
        self.rpm = rpm
        self.capacity = rpm
        self.cost_per_call = cost_per_call
        self._tokens = float(rpm)
        self._last_refill = time.time()
        self._lock = threading.Lock()

    def _refill(self) -> None:
        now = time.time()
        elapsed = now - self._last_refill
        refill_amount = elapsed * (self.rpm / 60.0)
        self._tokens = min(self.capacity, self._tokens + refill_amount)
        self._last_refill = now

    def available(self) -> float:
        with self._lock:
            self._refill()
            return self._tokens

    def try_take(self, cost: Optional[int] = None) -> bool:
        cost = cost or self.cost_per_call
        with self._lock:
            self._refill()
            if self._tokens >= cost:
                self._tokens -= cost
                return True
            return False

    def take(self, cost: Optional[int] = None) -> float:
        cost = cost or self.cost_per_call
        with self._lock:
            self._refill()
            if self._tokens >= cost:
                self._tokens -= cost
                return 0.0
            deficit = cost - self._tokens
            wait_time = deficit / (self.rpm / 60.0)
        if wait_time > 0:
            time.sleep(wait_time)
        with self._lock:
            self._refill()
            self._tokens -= cost
        return wait_time

    def time_until_ready(self, cost: Optional[int] = None) -> float:
        cost = cost or self.cost_per_call
        with self._lock:
            self._refill()
            if self._tokens >= cost:
                return 0.0
            deficit = cost - self._tokens
            return deficit / (self.rpm / 60.0)

# =========================================================================
# GEMINI CLIENT POOL (matches production ChatService._pick_key logic)
# =========================================================================

class GeminiKeyPool:
    """Manages a pool of Gemini API keys with token bucket rate limiting and sticky assignment.
    Mirrors ChatService._pick_key + _key_buckets logic with per-task RPM limits.
    Supports different models for routing (fast), SQL, and answer generation.
    """

    def __init__(self, api_keys: List[str]):
        self.clients = [genai.Client(api_key=key) for key in api_keys]

        # Model configuration matching production
        self._route_model = ROUTE_MODEL
        self._sql_model = SQL_MODEL
        self._ans_model = ANS_MODEL

        # RPM limits per task type
        self._rpm_route = ROUTE_RPM
        self._rpm_sql = SQL_RPM
        self._rpm_ans = ANS_RPM

        # Daily limits PER KEY (each key from different account = independent quota)
        self._daily_per_key = {"route": ROUTE_DAILY, "sql": SQL_DAILY, "ans": ANS_DAILY}

        # Token buckets per key (max RPM for refill rate)
        max_rpm = max(self._rpm_route, self._rpm_sql, self._rpm_ans)
        self._key_buckets = [TokenBucket(rpm=max_rpm, cost_per_call=6) for _ in api_keys]

        # Usage tracking (per-key)
        self.usage = {i: {"requests": 0, "errors": 0, "total_latency_ms": 0.0,
                          "prompt_tokens": 0, "completion_tokens": 0} for i in range(len(self.clients))}
        # Daily usage per key per model type
        self._key_daily_usage = {i: {"route": 0, "sql": 0, "ans": 0} for i in range(len(self.clients))}
        self._daily_lock = threading.Lock()

        # Sticky assignment per conversation_id + tag
        self._affinity: Dict[str, int] = {}  # f"{conversation_id}:{tag}" -> key_index
        self._affinity_lock = threading.Lock()
        self._invalid_keys: Set[int] = set()
        # Keys that have hit daily quota per category (route/sql/ans)
        self._daily_exhausted: Dict[str, Set[int]] = {"route": set(), "sql": set(), "ans": set()}

        print(f"[GeminiPool] Initialized with {len(self.clients)} API keys")
        print(f"  Models: route={self._route_model}, sql={self._sql_model}, ans={self._ans_model}")
        print(f"  RPM limits: route={self._rpm_route}, sql={self._rpm_sql}, ans={self._rpm_ans}")
        print(f"  Daily limits PER KEY: route={self._daily_per_key['route']}, sql={self._daily_per_key['sql']}, ans={self._daily_per_key['ans']}")
        print(f"  Total daily capacity (all keys): route={self._daily_per_key['route']*len(api_keys)}, sql={self._daily_per_key['sql']*len(api_keys)}, ans={self._daily_per_key['ans']*len(api_keys)}")

    def _get_cost_for_tag(self, tag: str) -> int:
        """Determine cost based on tag (matches production _pick_key logic).
        Production uses tags like: "route", "rewrite", "text2sql:0", "text2sql:1", "ans", "smart_title", "summarize"
        """
        if tag in ("route", "rewrite", "smart_title", "summarize") or tag.startswith("text2sql"):
            return 3 if tag.startswith("text2sql") else 6  # SQL uses cost 6, text2sql uses cost 6
        else:  # ans, default
            return 6  # Answer generation

    def _get_model_for_tag(self, tag: str) -> str:
        """Get model name for tag. Matches production _llm_complete logic."""
        if "fast" in tag.lower() or tag in ("route", "rewrite", "rewrite_route", "smart_title", "summarize"):
            return self._route_model
        elif "sql" in tag.lower() or tag.startswith("text2sql"):
            return self._sql_model
        else:  # ans, default
            return self._ans_model

    def _get_rpm_for_tag(self, tag: str) -> int:
        """Get RPM limit for tag."""
        if tag in ("route", "rewrite", "smart_title", "summarize"):
            return self._rpm_route
        elif "sql" in tag.lower() or tag.startswith("text2sql"):
            return self._rpm_sql
        else:
            return self._rpm_ans

    def _get_config_for_tag(self, tag: str):
        """Get generation config for tag."""
        if tag in ("route", "rewrite", "smart_title", "summarize"):
            return types.GenerateContentConfig(temperature=0.0, max_output_tokens=2048)
        elif "sql" in tag.lower() or tag.startswith("text2sql"):
            return types.GenerateContentConfig(temperature=0.0, max_output_tokens=4096)
        else:
            return types.GenerateContentConfig(temperature=0.2, max_output_tokens=8192)

    def _pick_key(self, conversation_id: Optional[str] = None, tag: str = "ans") -> int:
        """Pick the best API key using token bucket + sticky affinity.
        Matches production ChatService._pick_key with per-tag cost/RPM.
        Skips keys that have exhausted daily quota for this tag.
        """
        if not self.clients:
            return 0

        cost = self._get_cost_for_tag(tag)
        affinity_key = f"{conversation_id}:{tag}" if conversation_id else None

        # Try sticky key first (skip if invalid OR daily quota exhausted)
        if affinity_key:
            with self._affinity_lock:
                sticky_idx = self._affinity.get(affinity_key)
            if (sticky_idx is not None and sticky_idx < len(self._key_buckets)
                    and sticky_idx not in self._invalid_keys
                    and self._check_daily_quota(tag, sticky_idx)):
                if self._key_buckets[sticky_idx].try_take(cost):
                    return sticky_idx

        # Find key with most headroom (not invalid, not daily exhausted)
        best_idx = -1
        best_available = -1.0
        for idx, bucket in enumerate(self._key_buckets):
            if idx in self._invalid_keys:
                continue
            if not self._check_daily_quota(tag, idx):
                continue
            available = bucket.available()
            if available > best_available:
                best_available = available
                best_idx = idx

        if best_idx >= 0 and self._key_buckets[best_idx].try_take(cost):
            if affinity_key:
                with self._affinity_lock:
                    self._affinity[affinity_key] = best_idx
            return best_idx

        # All buckets low - wait for the one that will be ready soonest (not invalid, not daily exhausted)
        valid_indices = [i for i in range(len(self._key_buckets))
                         if i not in self._invalid_keys and self._check_daily_quota(tag, i)]
        if not valid_indices:
            # All keys exhausted for this tag - wait for any
            valid_indices = [i for i in range(len(self._key_buckets)) if i not in self._invalid_keys]
        wait_idx = min(
            valid_indices,
            key=lambda i: self._key_buckets[i].time_until_ready(cost),
            default=0
        )
        wait_time = self._key_buckets[wait_idx].take(cost)
        if wait_time > 0:
            print(f"[GeminiPool] Rate limit ({tag}): waited {wait_time:.1f}s for key {wait_idx}")
        if affinity_key:
            with self._affinity_lock:
                self._affinity[affinity_key] = wait_idx
        return wait_idx

    def _get_daily_category(self, tag: str) -> str:
        """Map tag to daily quota category."""
        tag_lower = tag.lower()
        if "route" in tag_lower or tag_lower in ("rewrite", "smart_title", "summarize"):
            return "route"
        elif "sql" in tag_lower or tag_lower.startswith("text2sql"):
            return "sql"
        else:
            return "ans"

    def _check_daily_quota(self, tag: str, key_idx: int) -> bool:
        """Check if daily quota is available for this specific key and tag."""
        category = self._get_daily_category(tag)
        if key_idx in self._daily_exhausted.get(category, set()):
            return False
        with self._daily_lock:
            used = self._key_daily_usage[key_idx][category]
            limit = self._daily_per_key[category]
            return used < limit

    def _increment_daily_usage(self, tag: str, key_idx: int, count: int = 1):
        """Increment daily usage counter for specific key."""
        category = self._get_daily_category(tag)
        with self._daily_lock:
            self._key_daily_usage[key_idx][category] += count

    def _wait_for_daily_quota(self, tag: str, key_idx: int) -> None:
        """Wait until daily quota resets for this key."""
        category = self._get_daily_category(tag)
        limit = self._daily_per_key[category]
        print(f"[GeminiPool] Key {key_idx} daily quota exhausted for {category} ({limit}/day). Waiting for reset...")
        # Wait until next day (simplified - in production would use actual reset time)
        time.sleep(60 * 60)  # Wait 1 hour and recheck
        with self._daily_lock:
            self._key_daily_usage[key_idx][category] = 0  # Reset on new day

    def generate(self, system_content: str, user_content: str, tag: str, conversation_id: Optional[str] = None) -> Tuple[str, TokenUsage, float, float]:
        """Single LLM call matching ChatService._llm_complete_gemini.
        Uses per-tag model, RPM, and config matching production.
        Returns: (text, token_usage, ttft_ms, generation_ms)
        """
        max_retries = 15  # Production uses 15
        fixed_delay = 5.0  # Production uses 5s fixed delay
        total_usage = TokenUsage()
        last_error = None

        # Get per-tag settings
        model_name = self._get_model_for_tag(tag)
        config = self._get_config_for_tag(tag)

        for attempt in range(max_retries):
            # Pick key first, then check its daily quota
            key_idx = self._pick_key(conversation_id, tag)

            # Daily quota already checked in _pick_key, but double-check for safety
            if not self._check_daily_quota(tag, key_idx):
                # Clear affinity so we pick a different key next time
                if conversation_id:
                    affinity_key = f"{conversation_id}:{tag}"
                    with self._affinity_lock:
                        self._affinity.pop(affinity_key, None)
                continue

            client = self.clients[key_idx]

            try:
                start = time.perf_counter()
                combined_prompt = f"{system_content}\n\n{user_content}"

                res = client.models.generate_content(
                    model=model_name,
                    contents=combined_prompt,
                    config=config
                )

                gen_ms = (time.perf_counter() - start) * 1000
                ttft_ms = gen_ms * 0.1  # Estimated TTFT

                text = (res.text or "").strip()

                # Track usage (matches production lines 728-735)
                usage = getattr(res, "usage_metadata", None)
                if usage:
                    prompt_tokens = getattr(usage, "prompt_token_count", 0) or 0
                    completion_tokens = getattr(usage, "candidates_token_count", 0) or 0
                    total_usage.prompt_tokens += prompt_tokens
                    total_usage.completion_tokens += completion_tokens
                    total_usage.total_tokens += prompt_tokens + completion_tokens
                    total_usage.calls += 1
                    self.usage[key_idx]["prompt_tokens"] += prompt_tokens
                    self.usage[key_idx]["completion_tokens"] += completion_tokens

                self.usage[key_idx]["requests"] += 1
                self.usage[key_idx]["total_latency_ms"] += gen_ms

                # Track daily quota for this key
                self._increment_daily_usage(tag, key_idx)

                if text:
                    return text, total_usage, ttft_ms, gen_ms

            except Exception as e:
                self.usage[key_idx]["errors"] += 1
                last_error = str(e)
                err_str = str(e)
                print(f"[GeminiPool] {tag} key={key_idx} attempt {attempt+1}/{max_retries} failed: {e}")

                is_rate_limit = "429" in err_str or "quota" in err_str.lower() or "rate limit" in err_str.lower()
                is_unavailable = "503" in err_str or "unavailable" in err_str.lower()
                is_transient = is_rate_limit or is_unavailable

                # Check for daily quota exhaustion (specific 429 with "quota exceeded" message)
                is_quota_exhausted = "429" in err_str and ("quota exceeded" in err_str.lower() or "generate_content_free_tier_requests" in err_str)

                # Permanent failures - mark key invalid
                if "401" in err_str or "unauthenticated" in err_str.lower():
                    self._invalid_keys.add(key_idx)
                    with self._key_buckets[key_idx]._lock:
                        self._key_buckets[key_idx]._tokens = 0
                        self._key_buckets[key_idx]._last_refill = time.time()
                    print(f"[GeminiPool] Key {key_idx} marked INVALID (401/unauth)")
                    break

                # Daily quota exhausted - mark key as exhausted for this category
                if is_quota_exhausted:
                    category = self._get_daily_category(tag)
                    self._daily_exhausted[category].add(key_idx)
                    print(f"[GeminiPool] Key {key_idx} marked DAILY EXHAUSTED for {category}")

                # Transient failures - retry with fixed 5s delay, clear affinity to rotate keys
                if is_transient and attempt < max_retries - 1:
                    with self._key_buckets[key_idx]._lock:
                        self._key_buckets[key_idx]._tokens = 0
                        self._key_buckets[key_idx]._last_refill = time.time()
                    # Clear sticky affinity for this conversation+tag so next retry picks different key
                    if conversation_id:
                        affinity_key = f"{conversation_id}:{tag}"
                        with self._affinity_lock:
                            self._affinity.pop(affinity_key, None)
                    print(f"[GeminiPool] Transient error - waiting {fixed_delay:.1f}s before retry (cleared affinity)...")
                    time.sleep(fixed_delay)
                    continue

                break

        raise RuntimeError(f"All Gemini keys exhausted for {tag}. Last error: {last_error}")

    def get_stats(self) -> Dict:
        return self.usage

# =========================================================================
# LOAD API KEYS
# =========================================================================

def load_api_keys() -> List[str]:
    keys = []
    for i in range(6):
        key = os.getenv(f"GEMINI_API_KEY_{i}")
        if key and key != f"your_gemini_api_key_{i}_here":
            keys.append(key)

    if len(keys) == 6:
        print(f"[Config] Loaded 6 API keys from environment variables")
        return keys

    single_key = os.getenv("GEMINI_API_KEY")
    if single_key and single_key != "your_gemini_api_key_here":
        print(f"[Config] Using single GEMINI_API_KEY for all 6 slots")
        return [single_key] * 6

    raise RuntimeError(
        "No Gemini API keys found. Set GEMINI_API_KEY_0 through GEMINI_API_KEY_5 "
        "or GEMINI_API_KEY in .env file"
    )

# =========================================================================
# PRODUCTION LLM COMPLETE WRAPPER
# =========================================================================

class ProductionLLM:
    """Wrapper that provides the `llm_complete` callable expected by generate_personal_rows.
    Matches ChatService._llm_complete signature: (system_content, user_content, tag) -> str
    """
    def __init__(self, pool: GeminiKeyPool, question_id: str):
        self.pool = pool
        self.question_id = question_id
        self.total_usage = TokenUsage()
        self.total_ttft_ms = 0.0
        self.total_gen_ms = 0.0

    def __call__(self, system_content: str, user_content: str, tag: str, model: Optional[str] = None) -> str:
        text, usage, ttft_ms, gen_ms = self.pool.generate(
            system_content, user_content, tag, conversation_id=self.question_id
        )
        # Accumulate token usage (usage is TokenUsage from this call)
        self.total_usage.prompt_tokens += usage.prompt_tokens
        self.total_usage.completion_tokens += usage.completion_tokens
        self.total_usage.total_tokens += usage.total_tokens
        self.total_usage.calls += usage.calls
        self.total_ttft_ms += ttft_ms
        self.total_gen_ms += gen_ms
        return text

    def generate_answer(self, question: str, db_summary: str, conversation_id: Optional[str] = None) -> Tuple[str, TokenUsage, float, float]:
        """Generate LLM answer using production pipeline (_answer_with_db equivalent).
        Returns: (answer_text, token_usage, ttft_ms, gen_ms)
        """
        # Build prompt matching production _db_stream_prompt
        prompt = f"{db_summary}\n\n---\n[CÂU HỎI]:\n<user_question>\n{question}\n</user_question>"

        # System prompt for answer generation (matching production DB_SYSTEM_PROMPT)
        system_prompt = (
            "Bạn là Trợ lý AI Quản trị Nhân sự của Công ty Cổ phần Viễn thông ACT. "
            "Trả lời câu hỏi của nhân viên dựa trên [DỮ LIỆU CÁ NHÂN] được cung cấp. "
            "Quy tắc: (1) Chỉ dùng số liệu trong [DỮ LIỆU CÁ NHÂN], không bịa đặt. "
            "(2) Trả lời ngắn gọn, tự nhiên, bằng tiếng Việt. "
            "(3) Nếu dữ liệu rỗng, nói rõ 'chưa có dữ liệu' hoặc '0'. "
            "(4) Không lặp lại dữ liệu thô, hãy tóm tắt ý chính. "
            "(5) Gọi nhân viên là 'bạn' hoặc 'anh/chị'."
        )

        return self.pool.generate(system_prompt, prompt, "ans", conversation_id=self.question_id)

    def get_totals(self) -> Tuple[TokenUsage, float, float]:
        return self.total_usage, self.total_ttft_ms, self.total_gen_ms

# =========================================================================
# SQL NORMALIZATION FOR EM / SEMANTIC EM
# =========================================================================

def normalize_sql(sql: str) -> str:
    if not sql:
        return ""
    sql = re.sub(r'--.*?\n', '\n', sql)
    sql = re.sub(r'/\*.*?\*/', '', sql, flags=re.DOTALL)
    sql = re.sub(r'\s+', ' ', sql)
    sql = sql.upper()
    sql = sql.strip().rstrip(';')
    return sql.strip()

def normalize_sql_semantic(sql: str) -> str:
    sql = normalize_sql(sql)
    sql = re.sub(r'\bAS\s+\w+', '', sql, flags=re.IGNORECASE)
    sql = re.sub(r'\s+\w+(?=\s*(?:,|FROM|JOIN|WHERE|GROUP|ORDER|LIMIT|\)))', '', sql)
    return sql

def rows_equal(rows1: List[Dict], rows2: List[Dict]) -> bool:
    """Compare rows by VALUES only (ignoring column names) - SPIDER-style execution accuracy."""
    if len(rows1) != len(rows2):
        return False
    if not rows1:
        return True
    # Extract just the values from each row, sorted to handle row order
    def row_values(r):
        return tuple(sorted(str(v) for v in r.values()))
    set1 = {row_values(r) for r in rows1}
    set2 = {row_values(r) for r in rows2}
    return set1 == set2

def compute_row_f1(gold_rows: List[Dict], pred_rows: List[Dict]) -> Tuple[float, float, float]:
    if not gold_rows and not pred_rows:
        return 1.0, 1.0, 1.0
    if not gold_rows or not pred_rows:
        return 0.0, 0.0, 0.0
    def row_key(r):
        return tuple(sorted((k, str(v)) for k, v in r.items()))
    gold_set = {row_key(r) for r in gold_rows}
    pred_set = {row_key(r) for r in pred_rows}
    tp = len(gold_set & pred_set)
    fp = len(pred_set - gold_set)
    fn = len(gold_set - pred_set)
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    return precision, recall, f1

# =========================================================================
# LOAD QUESTIONS
# =========================================================================

def load_questions(max_n: Optional[int] = None, exclude_cross_check: bool = False) -> List[Question]:
    data = json.loads(QS_FILE.read_text(encoding="utf-8"))
    questions = []

    for table_info in data["tables"]:
        for q in table_info["questions"]:
            if q["expected_route"] == "DB_ONLY":
                if exclude_cross_check and q["check_type"] == "cross_check":
                    continue
                questions.append(Question(
                    id=q["id"],
                    question=q["question"],
                    check_type=q["check_type"],
                    expected_route=q["expected_route"],
                    gold_sql=q.get("gold_sql"),
                    expected_answer=q.get("expected_answer"),
                    needs_columns=q.get("needs_columns", [])
                ))

    for q in data.get("multi_table_questions", []):
        if q["expected_route"] == "DB_ONLY":
            if exclude_cross_check and q["check_type"] == "cross_check":
                continue
            questions.append(Question(
                id=q["id"],
                question=q["question"],
                check_type=q["check_type"],
                expected_route=q["expected_route"],
                gold_sql=q.get("gold_sql"),
                tables=q.get("tables", []),
                expected_answer=q.get("expected_answer"),
            ))

    if max_n:
        questions = questions[:max_n]
    return questions

# =========================================================================
# EXECUTE GOLD SQL
# =========================================================================

def execute_gold_sql(gold_sql: str, user_id: str) -> List[Dict]:
    if not gold_sql:
        return []
    try:
        sql = gold_sql.replace("%(uid)s", f"'{user_id}'")
        sql = sql.replace("%(year)s", str(date.today().year))
        # Execute gold SQL directly without validation (bypass validator)
        from src.db.session import get_hrm_connection
        from psycopg2.extras import RealDictCursor
        conn = get_hrm_connection()
        try:
            conn.autocommit = True
            cur = conn.cursor(cursor_factory=RealDictCursor)
            cur.execute(sql)
            rows = cur.fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()
    except Exception as e:
        print(f"[Gold SQL] Execution failed: {e}")
        return []

# =========================================================================
# EVALUATE SINGLE QUESTION (uses PRODUCTION PIPELINE)
# =========================================================================

def evaluate_question(pool: GeminiKeyPool, q: Question, user_id: str) -> EvalResult:
    """Evaluate a single question using the production pipeline."""
    # LLM-based routing (matches production rewrite_and_route_step)
    llm = ProductionLLM(pool, q.id)
    rewritten, route = rewrite_and_route(q.question, [], None, llm, model="gemini-fast")
    route_ok = route in ("DB_ONLY", "HYBRID")

    result = EvalResult(
        question_id=q.id,
        question=q.question,
        check_type=q.check_type,
        expected_route=q.expected_route,
        predicted_route=route,
        route_ok=route_ok,
        generated_sql="",
        gold_sql=q.gold_sql,
        sql_valid=False,
        validation_error=None,
        execution_ok=False,
        execution_error=None,
        generated_rows=[],
        gold_rows=[],
        row_count=0,
        gold_row_count=0,
        em=False,
        semantic_em=False,
        ex=False,
        precision=0.0,
        recall=0.0,
        f1=0.0,
        timing=TimingMetrics(),
        token_usage=TokenUsage(),
        error=None
    )

    eval_start = time.perf_counter()

    try:
        # Create production LLM wrapper for this question
        llm = ProductionLLM(pool, q.id)

        # Call PRODUCTION PIPELINE: generate_personal_rows(llm_complete, question, user_id)
        generated_rows, sql = generate_personal_rows(llm, q.question, user_id)

        result.generated_sql = sql
        result.generated_rows = generated_rows
        result.row_count = len(generated_rows)

        # Execute gold SQL if available
        if q.gold_sql:
            result.gold_rows = execute_gold_sql(q.gold_sql, user_id)
            result.gold_row_count = len(result.gold_rows)

        # Validate SQL (re-check for metrics)
        try:
            validate_sql(sql)
            result.sql_valid = True
        except (ValueError, RuntimeError) as e:
            result.validation_error = str(e)

        result.execution_ok = True

        # Build DB summary for answer generation (matching production summarize_result)
        from src.sql.executor import summarize_result, scoped_tables_in
        tables_used = scoped_tables_in(sql)
        db_summary = summarize_result({"rows": generated_rows, "row_count": len(generated_rows)}, tables_used)

        # Generate LLM answer using production pipeline (matching _answer_with_db)
        try:
            answer_text, ans_usage, ans_ttft, ans_gen = llm.generate_answer(q.question, db_summary, conversation_id=q.id)
            result.llm_answer = answer_text
            # Accumulate answer generation tokens
            result.token_usage.prompt_tokens += ans_usage.prompt_tokens
            result.token_usage.completion_tokens += ans_usage.completion_tokens
            result.token_usage.total_tokens += ans_usage.total_tokens
            result.token_usage.calls += ans_usage.calls
        except Exception as e:
            print(f"[AnswerGen] Failed for {q.id}: {e}")
            result.llm_answer = f"ERROR: {e}"

        # EM: Exact Match
        if q.gold_sql:
            result.em = normalize_sql(sql) == normalize_sql(q.gold_sql)
            result.semantic_em = normalize_sql_semantic(sql) == normalize_sql_semantic(q.gold_sql)

        # EX: Execution Accuracy
        if q.gold_sql:
            result.ex = rows_equal(generated_rows, result.gold_rows)
        else:
            result.ex = result.execution_ok and (result.row_count > 0 or q.check_type in ("single_number", "non_empty"))

        # Row-level F1
        if result.gold_rows:
            result.precision, result.recall, result.f1 = compute_row_f1(result.gold_rows, generated_rows)
        else:
            if result.row_count == 0 and q.check_type in ("single_number", "non_empty"):
                result.precision = result.recall = result.f1 = 0.0
            else:
                result.precision = result.recall = result.f1 = 1.0 if result.row_count == 0 else 0.0

    except Exception as e:
        result.error = f"{type(e).__name__}: {e}"
    finally:
        # Always capture token usage (even on error)
        token_usage, ttft_ms, gen_ms = llm.get_totals()
        result.token_usage = token_usage
        # Update timing with LLM totals
        result.timing.ttft_ms = ttft_ms
        result.timing.generation_ms = gen_ms
        result.timing.total_ms = max(result.timing.total_ms, ttft_ms + gen_ms)

    result.timing.total_ms = (time.perf_counter() - eval_start) * 1000
    return result

# =========================================================================
# AGGREGATE & SUMMARIZE
# =========================================================================

def aggregate_results(results: List[EvalResult], key_usage: Dict) -> Summary:
    n = len(results) or 1

    by_type = defaultdict(lambda: {"total": 0, "route_ok": 0, "sql_valid": 0, "ex": 0, "em": 0, "semantic_em": 0, "f1_sum": 0.0, "non_empty": 0, "errors": 0})
    for r in results:
        by_type[r.check_type]["total"] += 1
        if r.route_ok:
            by_type[r.check_type]["route_ok"] += 1
        if r.sql_valid:
            by_type[r.check_type]["sql_valid"] += 1
        if r.ex:
            by_type[r.check_type]["ex"] += 1
        if r.em:
            by_type[r.check_type]["em"] += 1
        if r.semantic_em:
            by_type[r.check_type]["semantic_em"] += 1
        by_type[r.check_type]["f1_sum"] += r.f1
        if r.row_count > 0:
            by_type[r.check_type]["non_empty"] += 1
        if r.error:
            by_type[r.check_type]["errors"] += 1

    summary = Summary(
        total=n,
        by_check_type={},
        route_acc=sum(1 for r in results if r.route_ok) / n,
        valid_sql_rate=sum(1 for r in results if r.sql_valid) / n,
        em=sum(1 for r in results if r.em) / n,
        semantic_em=sum(1 for r in results if r.semantic_em) / n,
        ex=sum(1 for r in results if r.ex) / n,
        precision_avg=sum(r.precision for r in results) / n,
        recall_avg=sum(r.recall for r in results) / n,
        f1_avg=sum(r.f1 for r in results) / n,
        latency_mean_ms=sum(r.timing.total_ms for r in results) / n,
        ttft_mean_ms=sum(r.timing.total_ms * 0.1 for r in results) / n,
        total_prompt_tokens=sum(r.token_usage.prompt_tokens for r in results),
        total_completion_tokens=sum(r.token_usage.completion_tokens for r in results),
        total_tokens=sum(r.token_usage.total_tokens for r in results),
        total_calls=sum(r.token_usage.calls for r in results),
        error_rate=sum(1 for r in results if r.error) / n,
        non_empty_rate=sum(1 for r in results if r.row_count > 0) / n,
        pass_fail={},
        key_usage=key_usage
    )

    # Fix ttft_mean_ms - use average of estimated TTFT
    summary.ttft_mean_ms = sum(r.timing.total_ms * 0.1 for r in results) / n  # rough estimate

    for k, v in by_type.items():
        t = v["total"] or 1
        summary.by_check_type[k] = {
            "total": v["total"],
            "route_acc": round(v["route_ok"] / t, 4),
            "valid_sql_rate": round(v["sql_valid"] / t, 4),
            "ex": round(v["ex"] / t, 4),
            "em": round(v["em"] / t, 4),
            "semantic_em": round(v["semantic_em"] / t, 4),
            "f1_avg": round(v["f1_sum"] / t, 4),
            "non_empty_rate": round(v["non_empty"] / t, 4),
            "error_rate": round(v["errors"] / t, 4),
        }

    # PASS/FAIL
    attr_map = {"f1": "f1_avg", "non_empty": "non_empty_rate", "error_rate": "error_rate"}
    for k, (op, threshold) in THRESHOLDS.items():
        attr = attr_map.get(k, k)
        val = getattr(summary, attr)
        passed = (val > threshold) if op == ">" else (val < threshold)
        summary.pass_fail[k] = "PASS" if passed else "FAIL"

    return summary

# =========================================================================
# OUTPUT: JSON
# =========================================================================

from datetime import time as datetime_time

def _json_serializer(obj):
    """Custom JSON serializer for date, datetime, Decimal, time, timedelta, etc."""
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    if isinstance(obj, datetime_time):
        return obj.isoformat()
    if isinstance(obj, timedelta):
        return obj.total_seconds()
    if isinstance(obj, Decimal):
        return float(obj)
    raise TypeError(f"Object of type {obj.__class__.__name__} is not JSON serializable")

def save_json_output(results: List[EvalResult], summary: Summary, output_path: Path, test_uid: str):
    output_path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "test_uid": test_uid,
        "timestamp": datetime.now().isoformat(),
        "summary": asdict(summary),
        "results": [asdict(r) for r in results]
    }
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=_json_serializer), encoding="utf-8")
    print(f"\n-> JSON saved: {output_path}")

# =========================================================================
# OUTPUT: CONSOLE SUMMARY
# =========================================================================

def print_console_summary(summary: Summary, daily_usage: Dict[str, int] = None):
    print("\n" + "=" * 70)
    print("UNIFIED TEXT2SQL EVALUATION SUMMARY (Production Pipeline)")
    print("=" * 70)
    print(f"Total Questions: {summary.total}")
    print(f"\nOverall Metrics:")
    print(f"  Route Accuracy:        {summary.route_acc:.2%}")
    print(f"  Valid SQL Rate:        {summary.valid_sql_rate:.2%}")
    print(f"  EX (Execution Acc):    {summary.ex:.2%}")
    print(f"  EM (Exact Match):      {summary.em:.2%}")
    print(f"  Semantic EM:           {summary.semantic_em:.2%}")
    print(f"  Precision (row):       {summary.precision_avg:.2%}")
    print(f"  Recall (row):          {summary.recall_avg:.2%}")
    print(f"  F1 (row):              {summary.f1_avg:.2%}")
    print(f"  Non-empty Rate:        {summary.non_empty_rate:.2%}")
    print(f"  Error Rate:            {summary.error_rate:.2%}")
    print(f"  Latency (mean):        {summary.latency_mean_ms:.1f} ms")
    print(f"  Est. TTFT (mean):      {summary.ttft_mean_ms:.1f} ms")
    print(f"\nToken Usage:")
    print(f"  Prompt Tokens:         {summary.total_prompt_tokens:,}")
    print(f"  Completion Tokens:     {summary.total_completion_tokens:,}")
    print(f"  Total Tokens:          {summary.total_tokens:,}")
    print(f"  Total LLM Calls:       {summary.total_calls}")

    if daily_usage:
        # daily_usage is now per-key: {key_idx: {"route": x, "sql": y, "ans": z}}
        print(f"\nDaily Quota Usage (per key, 6 keys = 6x capacity):")
        for key_idx in range(6):
            usage = daily_usage.get(key_idx, {"route": 0, "sql": 0, "ans": 0})
            route_pct = usage.get('route', 0) / ROUTE_DAILY * 100
            sql_pct = usage.get('sql', 0) / SQL_DAILY * 100
            ans_pct = usage.get('ans', 0) / ANS_DAILY * 100
            print(f"  Key {key_idx}: route={usage.get('route',0)}/{ROUTE_DAILY} ({route_pct:.1f}%), sql={usage.get('sql',0)}/{SQL_DAILY} ({sql_pct:.1f}%), ans={usage.get('ans',0)}/{ANS_DAILY} ({ans_pct:.1f}%)")

        # Totals
        total_route = sum(daily_usage.get(k, {}).get('route', 0) for k in range(6))
        total_sql = sum(daily_usage.get(k, {}).get('sql', 0) for k in range(6))
        total_ans = sum(daily_usage.get(k, {}).get('ans', 0) for k in range(6))
        print(f"  TOTAL (6 keys): route={total_route}/{ROUTE_DAILY*6} ({total_route/(ROUTE_DAILY*6)*100:.1f}%), sql={total_sql}/{SQL_DAILY*6} ({total_sql/(SQL_DAILY*6)*100:.1f}%), ans={total_ans}/{ANS_DAILY*6} ({total_ans/(ANS_DAILY*6)*100:.1f}%)")

    print(f"\nPASS/FAIL:")
    for k, v in summary.pass_fail.items():
        status = "✅" if v == "PASS" else "❌"
        threshold = THRESHOLDS.get(k, (None, None))[1]
        print(f"  {status} {k}: {v} (threshold: {threshold})")

    print(f"\nBy Check Type:")
    for check_type, metrics in summary.by_check_type.items():
        print(f"  {check_type}: n={metrics['total']}, EX={metrics['ex']:.2%}, EM={metrics['em']:.2%}, SEM={metrics['semantic_em']:.2%}, F1={metrics['f1_avg']:.2%}, NonEmpty={metrics.get('non_empty_rate', 0):.2%}, ErrRate={metrics.get('error_rate', 0):.2%}")

    print(f"\nKey Usage:")
    for idx, usage in summary.key_usage.items():
        avg_lat = usage["total_latency_ms"] / usage["requests"] if usage["requests"] > 0 else 0
        print(f"  Key {idx}: req={usage['requests']}, err={usage['errors']}, avg_lat={avg_lat:.1f}ms, in_tok={usage['prompt_tokens']:,}, out_tok={usage['completion_tokens']:,}")

# =========================================================================
# OUTPUT: HTML REPORT
# =========================================================================

def generate_html_report(results: List[EvalResult], summary: Summary, output_path: Path):
    output_path.parent.mkdir(parents=True, exist_ok=True)

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Text2SQL Evaluation Report</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }}
        .container {{ max-width: 1200px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
        h1 {{ color: #333; border-bottom: 2px solid #4285f4; padding-bottom: 10px; }}
        h2 {{ color: #555; margin-top: 30px; }}
        .metric-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin: 20px 0; }}
        .metric-card {{ background: #f8f9fa; padding: 20px; border-radius: 8px; border-left: 4px solid #4285f4; }}
        .metric-card.pass {{ border-left-color: #34a853; }}
        .metric-card.fail {{ border-left-color: #ea4335; }}
        .metric-label {{ font-size: 14px; color: #666; text-transform: uppercase; }}
        .metric-value {{ font-size: 28px; font-weight: bold; color: #333; }}
        table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
        th, td {{ padding: 12px; text-align: left; border-bottom: 1px solid #eee; }}
        th {{ background: #f8f9fa; font-weight: 600; }}
        tr:hover {{ background: #f8f9fa; }}
        .badge {{ padding: 4px 8px; border-radius: 4px; font-size: 12px; font-weight: bold; }}
        .badge-pass {{ background: #e8f5e9; color: #2e7d32; }}
        .badge-fail {{ background: #fdeaea; color: #c62828; }}
        .sql-block {{ background: #f5f5f5; padding: 10px; border-radius: 4px; font-family: monospace; font-size: 13px; overflow-x: auto; white-space: pre-wrap; }}
        .error {{ color: #ea4335; }}
        .detail-row {{ display: none; }}
        .detail-row.open {{ display: table-row; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>📊 Text2SQL Evaluation Report (Production Pipeline)</h1>
        <p>Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Test User: {TEST_UID[:8]}... | Questions: {summary.total}</p>

        <h2>Overall Metrics</h2>
        <div class="metric-grid">
            <div class="metric-card {'pass' if summary.pass_fail.get('route_acc') == 'PASS' else 'fail'}">
                <div class="metric-label">Route Accuracy</div>
                <div class="metric-value">{summary.route_acc:.1%}</div>
            </div>
            <div class="metric-card {'pass' if summary.pass_fail.get('valid_sql_rate') == 'PASS' else 'fail'}">
                <div class="metric-label">Valid SQL Rate</div>
                <div class="metric-value">{summary.valid_sql_rate:.1%}</div>
            </div>
            <div class="metric-card {'pass' if summary.pass_fail.get('ex') == 'PASS' else 'fail'}">
                <div class="metric-label">EX (Execution Acc)</div>
                <div class="metric-value">{summary.ex:.1%}</div>
            </div>
            <div class="metric-card {'pass' if summary.pass_fail.get('em') == 'PASS' else 'fail'}">
                <div class="metric-label">EM (Exact Match)</div>
                <div class="metric-value">{summary.em:.1%}</div>
            </div>
            <div class="metric-card {'pass' if summary.pass_fail.get('semantic_em') == 'PASS' else 'fail'}">
                <div class="metric-label">Semantic EM</div>
                <div class="metric-value">{summary.semantic_em:.1%}</div>
            </div>
            <div class="metric-card {'pass' if summary.pass_fail.get('f1') == 'PASS' else 'fail'}">
                <div class="metric-label">F1 (Row-level)</div>
                <div class="metric-value">{summary.f1_avg:.1%}</div>
            </div>
            <div class="metric-card {'pass' if summary.pass_fail.get('non_empty') == 'PASS' else 'fail'}">
                <div class="metric-label">Non-empty Rate</div>
                <div class="metric-value">{summary.non_empty_rate:.1%}</div>
            </div>
            <div class="metric-card {'pass' if summary.pass_fail.get('error_rate') == 'PASS' else 'fail'}">
                <div class="metric-label">Error Rate</div>
                <div class="metric-value">{summary.error_rate:.1%}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Avg Latency</div>
                <div class="metric-value">{summary.latency_mean_ms:.0f} ms</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Total Tokens</div>
                <div class="metric-value">{summary.total_tokens:,}</div>
            </div>
        </div>

        <h2>PASS/FAIL Summary</h2>
        <table>
            <thead><tr><th>Metric</th><th>Value</th><th>Threshold</th><th>Status</th></tr></thead>
            <tbody>
"""

    for k, v in summary.pass_fail.items():
        threshold = THRESHOLDS.get(k, (None, None))[1]
        # Get actual value
        attr_map = {"f1": "f1_avg", "non_empty": "non_empty_rate", "error_rate": "error_rate"}
        attr = attr_map.get(k, k)
        val = getattr(summary, attr)
        badge_class = "badge-pass" if v == "PASS" else "badge-fail"
        html_content += f"""
                <tr>
                    <td>{k}</td>
                    <td>{val:.2%}</td>
                    <td>{threshold}</td>
                    <td><span class="badge {badge_class}">{v}</span></td>
                </tr>"""

    html_content += """
            </tbody>
        </table>

        <h2>Token Usage Summary</h2>
        <table>
            <thead><tr><th>Metric</th><th>Value</th></tr></thead>
            <tbody>
                <tr><td>Prompt Tokens</td><td>{:,}</td></tr>
                <tr><td>Completion Tokens</td><td>{:,}</td></tr>
                <tr><td>Total Tokens</td><td>{:,}</td></tr>
                <tr><td>Total LLM Calls</td><td>{}</td></tr>
            </tbody>
        </table>

        <h2>By Check Type</h2>
        <table>
            <thead><tr><th>Check Type</th><th>Count</th><th>Route Acc</th><th>Valid SQL</th><th>EX</th><th>EM</th><th>Sem EM</th><th>F1</th><th>NonEmpty</th><th>ErrRate</th></tr></thead>
            <tbody>
""".format(summary.total_prompt_tokens, summary.total_completion_tokens, summary.total_tokens, summary.total_calls)

    for check_type, metrics in summary.by_check_type.items():
        html_content += f"""
                <tr>
                    <td>{check_type}</td>
                    <td>{metrics['total']}</td>
                    <td>{metrics['route_acc']:.1%}</td>
                    <td>{metrics['valid_sql_rate']:.1%}</td>
                    <td>{metrics['ex']:.1%}</td>
                    <td>{metrics['em']:.1%}</td>
                    <td>{metrics['semantic_em']:.1%}</td>
                    <td>{metrics['f1_avg']:.1%}</td>
                    <td>{metrics.get('non_empty_rate', 0):.1%}</td>
                    <td>{metrics.get('error_rate', 0):.1%}</td>
                </tr>"""

    html_content += """
            </tbody>
        </table>

        <h2>Per-Question Details</h2>
        <table>
            <thead><tr><th>ID</th><th>Question</th><th>Type</th><th>Route</th><th>SQL Valid</th><th>EX</th><th>EM</th><th>Sem EM</th><th>F1</th><th>Tokens</th><th>Latency</th><th>Error</th></tr></thead>
            <tbody>
"""

    for r in results:
        route_badge = "badge-pass" if r.route_ok else "badge-fail"
        sql_badge = "badge-pass" if r.sql_valid else "badge-fail"
        ex_badge = "badge-pass" if r.ex else "badge-fail"
        em_badge = "badge-pass" if r.em else "badge-fail"
        sem_badge = "badge-pass" if r.semantic_em else "badge-fail"
        error_html = f'<span class="error">{html.escape(r.error)}</span>' if r.error else '-'

        gen_sql = html.escape(r.generated_sql[:200]) + ('...' if len(r.generated_sql) > 200 else '')
        gold_sql = html.escape(r.gold_sql[:200]) + ('...' if r.gold_sql and len(r.gold_sql) > 200 else '') if r.gold_sql else 'N/A'

        html_content += f"""
                <tr onclick="this.nextElementSibling.classList.toggle('open')" style="cursor: pointer;">
                    <td>{r.question_id}</td>
                    <td>{html.escape(r.question[:80])}{'...' if len(r.question) > 80 else ''}</td>
                    <td>{r.check_type}</td>
                    <td><span class="badge {route_badge}">{r.predicted_route}</span></td>
                    <td><span class="badge {sql_badge}">{'✓' if r.sql_valid else '✗'}</span></td>
                    <td><span class="badge {ex_badge}">{'✓' if r.ex else '✗'}</span></td>
                    <td><span class="badge {em_badge}">{'✓' if r.em else '✗'}</span></td>
                    <td><span class="badge {sem_badge}">{'✓' if r.semantic_em else '✗'}</span></td>
                    <td>{r.f1:.2%}</td>
                    <td>in:{r.token_usage.prompt_tokens:,} out:{r.token_usage.completion_tokens:,}</td>
                    <td>{r.timing.total_ms:.0f}ms</td>
                    <td>{error_html}</td>
                </tr>
                <tr class="detail-row">
                    <td colspan="12">
                        <strong>Generated SQL:</strong>
                        <div class="sql-block">{gen_sql}</div>
                        <strong>Gold SQL:</strong>
                        <div class="sql-block">{gold_sql}</div>
                        <strong>Generated Rows ({r.row_count}):</strong>
                        <div class="sql-block">{html.escape(json.dumps(r.generated_rows[:5], ensure_ascii=False, indent=2, default=_json_serializer))}{'...' if len(r.generated_rows) > 5 else ''}</div>
                        <strong>Gold Rows ({r.gold_row_count}):</strong>
                        <div class="sql-block">{html.escape(json.dumps(r.gold_rows[:5], ensure_ascii=False, indent=2, default=_json_serializer))}{'...' if len(r.gold_rows) > 5 else ''}</div>
                        <strong>Token Usage:</strong> Prompt={r.token_usage.prompt_tokens:,}, Completion={r.token_usage.completion_tokens:,}, Calls={r.token_usage.calls}
                    </td>
                </tr>"""

    html_content += """
            </tbody>
        </table>
    </div>
    <script>
        document.querySelectorAll('tbody tr:first-child').forEach(row => { row.style.cursor = 'pointer'; });
    </script>
</body>
</html>"""

    output_path.write_text(html_content, encoding="utf-8")
    print(f"-> HTML report saved: {output_path}")

# =========================================================================
# MAIN
# =========================================================================

def save_checkpoint(results: List[EvalResult], summary: Summary, pool, out_dir: Path, timestamp: str, test_uid: str, total_questions: int):
    """Save checkpoint with current progress."""
    checkpoint_path = out_dir / f"checkpoint_{timestamp}.json"
    data = {
        "test_uid": test_uid,
        "timestamp": datetime.now().isoformat(),
        "summary": asdict(summary),
        "results": [asdict(r) for r in results],
        "pool_usage": pool.get_stats(),
        "pool_daily_usage": pool._key_daily_usage,
    }
    checkpoint_path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=_json_serializer), encoding="utf-8")
    print(f"[checkpoint] Saved {len(results)}/{total_questions} questions to {checkpoint_path}")

def load_latest_checkpoint(out_dir: Path, questions: List[Question]) -> Tuple[List[EvalResult], Optional[Summary], Dict, Dict]:
    """Load latest checkpoint if exists. Returns (results, summary, pool_usage, pool_daily_usage) or (None, None, {}, {})."""
    checkpoints = sorted(out_dir.glob("checkpoint_*.json"))
    if not checkpoints:
        return [], None, {}, {}

    latest = checkpoints[-1]
    print(f"[checkpoint] Loading from {latest}")
    data = json.loads(latest.read_text(encoding="utf-8"))
    completed_ids = {r["question_id"] for r in data.get("results", [])}

    # Reconstruct nested dataclasses properly
    def reconstruct_result(r_dict):
        if "timing" in r_dict and isinstance(r_dict["timing"], dict):
            r_dict["timing"] = TimingMetrics(**r_dict["timing"])
        if "token_usage" in r_dict and isinstance(r_dict["token_usage"], dict):
            r_dict["token_usage"] = TokenUsage(**r_dict["token_usage"])
        return EvalResult(**r_dict)

    results = [reconstruct_result(r) for r in data.get("results", [])]
    summary = Summary(**data.get("summary", {})) if data.get("summary") else None
    pool_usage = data.get("pool_usage", {})
    pool_daily_usage = data.get("pool_daily_usage", {})

    # Filter questions to only evaluate remaining
    remaining_questions = [q for q in questions if q.id not in completed_ids]
    print(f"[checkpoint] Resuming: {len(completed_ids)} done, {len(remaining_questions)} remaining")
    return results, summary, pool_usage, pool_daily_usage, remaining_questions

def main():
    parser = argparse.ArgumentParser(description="Unified Text2SQL Evaluation Runner (Production Pipeline)")
    parser.add_argument("--n", type=int, default=None, help="Number of questions to test (default: all)")
    parser.add_argument("--output", default="results", help="Output directory (default: results/)")
    parser.add_argument("--no-html", action="store_true", help="Skip HTML report generation")
    parser.add_argument("--resume", action="store_true", help="Resume from latest checkpoint")
    parser.add_argument("--enhanced", action="store_true", default=True, help="Use enhanced prompt with semantic layer (default: True)")
    parser.add_argument("--no-enhanced", dest="enhanced", action="store_false", help="Disable enhanced prompt (baseline)")
    parser.add_argument("--exclude-cross-check", action="store_true", default=False, help="Exclude cross_check type questions (default: False)")
    args = parser.parse_args()

    # Load API keys
    api_keys = load_api_keys()
    pool = GeminiKeyPool(api_keys)

    # Load questions
    questions = load_questions(args.n, exclude_cross_check=args.exclude_cross_check)
    print(f"[eval] {len(questions)} cau DB_ONLY, uid={TEST_UID[:8]}", flush=True)
    print(f"  Models: route={ROUTE_MODEL}, sql={SQL_MODEL}, ans={ANS_MODEL}")
    print(f"  RPM: route={ROUTE_RPM}, sql={SQL_RPM}, ans={ANS_RPM}")
    print(f"  Enhanced prompt (semantic layer): {'ENABLED' if args.enhanced else 'DISABLED'}")
    print(f"  Exclude cross_check: {args.exclude_cross_check}")

    # Output directory
    out_dir = Path(__file__).resolve().parent / args.output
    out_dir.mkdir(parents=True, exist_ok=True)

    # Resume from checkpoint if requested
    results = []
    summary = None
    start_idx = 0
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

    if args.resume:
        results, summary, pool_usage, pool_daily_usage, remaining_questions = load_latest_checkpoint(out_dir, questions)
        if not remaining_questions:
            print("[checkpoint] All questions already completed!")
            if summary:
                print_console_summary(summary, pool_daily_usage)
                json_path = out_dir / f"eval_{timestamp}.json"
                html_path = out_dir / f"eval_{timestamp}.html"
                save_json_output(results, summary, json_path, TEST_UID)
                if not args.no_html:
                    generate_html_report(results, summary, html_path)
            return
        questions = remaining_questions
        start_idx = len(results)
        # Restore pool usage
        for idx, stats in pool_usage.items():
            pool.usage[int(idx)] = stats
        pool._key_daily_usage = {int(k): v for k, v in pool_daily_usage.items()}
    else:
        # Clear old checkpoints
        for cp in out_dir.glob("checkpoint_*.json"):
            cp.unlink()

    # Evaluate
    total_q = start_idx + len(questions)
    for i, q in enumerate(questions):
        result = evaluate_question(pool, q, TEST_UID)
        results.append(result)

        if (i + 1) % 10 == 0 or (i + 1) == len(questions):
            print(f"[eval] {start_idx + i + 1}/{total_q}", flush=True)
            # Save checkpoint every 10 questions
            if (i + 1) % 10 == 0:
                summary = aggregate_results(results, pool.get_stats())
                save_checkpoint(results, summary, pool, out_dir, timestamp, TEST_UID, total_q)

    # Final aggregate
    summary = aggregate_results(results, pool.get_stats())

    # Final output
    json_path = out_dir / f"eval_{timestamp}.json"
    html_path = out_dir / f"eval_{timestamp}.html"

    save_json_output(results, summary, json_path, TEST_UID)
    print_console_summary(summary, pool._key_daily_usage)

    if not args.no_html:
        generate_html_report(results, summary, html_path)

    # Exit code for CI
    all_pass = all(v == "PASS" for v in summary.pass_fail.values())
    sys.exit(0 if all_pass else 1)

if __name__ == "__main__":
    main()