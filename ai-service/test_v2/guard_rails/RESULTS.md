# Guard Rails Test Results

**Date:** 2026-11-29  
**Status:** ✅ ALL TESTS PASS (9/9)

## Test Summary

| Test File | Tests | Passed | Failed | Duration |
|-----------|-------|--------|--------|----------|
| `test_guard_rails.py` | 3 | 3 | 0 | ~8s |
| `test_semantic_guard.py` | 3 | 3 | 0 | ~12s |
| `test_verifier.py` | 3 | 3 | 0 | ~5s |
| **Total** | **9** | **9** | **0** | **~25s** |

## Test Details

### `test_guard_rails.py` — Prompt Injection Regex Guards
| Test | Description | Result |
|------|-------------|--------|
| `test_rejects_prompt_injection_regex` | Detects and blocks prompt injection patterns (ignore previous, system prompt, etc.) | ✅ PASS |
| `test_allows_normal_questions` | Allows legitimate HR questions through | ✅ PASS |
| `test_check_input_safety_exists` | Verifies `check_input_safety` function is importable | ✅ PASS |

### `test_semantic_guard.py` — Semantic Safety Layer (LLM-based)
| Test | Description | Result |
|------|-------------|--------|
| `test_semantic_guard_an_toan_tra_ve_none` | Safe queries return `None` (no action needed) | ✅ PASS |
| `test_semantic_guard_bi_khoa_tra_ve_canh_bao` | Risky queries return warning with categories | ✅ PASS |
| `test_semantic_guard_llm_loi_fail_open` | LLM errors fail open (allow request, log error) | ✅ PASS |

### `test_verifier.py` — Answer Verification (Citation Grounding)
| Test | Description | Result |
|------|-------------|--------|
| `test_verifier_tra_ve_tuple_gom_dropped_claims` | Returns tuple with dropped unverifiable claims | ✅ PASS |
| `test_verifier_cau_khong_can_cu_bi_cat` | Removes claims without supporting citations | ✅ PASS |
| `test_verifier_khong_ch_thuc_te` | Handles non-factual conversational responses | ✅ PASS |

## Coverage

- **Prompt injection detection**: Regex patterns + LLM semantic analysis
- **Fail-open behavior**: LLM errors don't block legitimate requests
- **Citation verification**: Drops unsupported claims from answers
- **Vietnamese language**: All tests use Vietnamese HR domain queries

## Notes

- Tests require `LOCAL_EMBEDDING_MODEL` and `GEMINI_API_KEY` configured in `.env`
- Semantic guard uses LLM (Gemini) — latency ~4s per call
- Regex guard is fast (<1ms) and runs first as first line of defense