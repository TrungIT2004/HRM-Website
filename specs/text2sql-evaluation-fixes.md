## Problem Statement

The Text-to-SQL evaluation harness reports only **55.4% Execution Accuracy (EX)** against a **80%+ target**. Root cause analysis reveals **two categories of bugs**:

1. **Evaluation Harness Bugs** (immediate +13 EX): Gold SQL uses `%(year)s` parameter but `execute_gold_sql()` only replaces `%(uid)s`, causing 13/204 questions to have empty gold_rows → EX=False despite correct generated SQL.

2. **Prompt/Model Mismatch** (additional +25 EX): The production prompt encourages `CURRENT_DATE`-based time anchoring and omits mandatory context columns (`period_year`, `period_month`), while gold SQL uses "latest available period" (`ORDER BY DESC LIMIT 1`) and requires these columns.

3. **Router Model Bug**: Router (`rewrite_and_route` with tag `"rewrite_route"`) incorrectly uses `gemini-3.5-flash-lite` instead of configured `gemini-3.1-flash-lite` because tag matching logic excludes `"rewrite_route"`.

---

## Solution

Apply **five targeted fixes** across the evaluation harness and production prompt to raise EX from **55.4% → 81%+**:

| Fix | Location | Impact | Effort |
|-----|----------|--------|--------|
| F1: Router model tag | `run_unified_eval.py:_get_model_for_tag()` | +0 EX (correctness) | 1 line |
| F2: Gold SQL year param | `run_unified_eval.py:execute_gold_sql()` | **+13 EX** (61.8%) | 1 line |
| F3: Mandatory context columns | `text2sql.py:TEXT2SQL_SYSTEM` + FEW_SHOTS | **+10 EX** (71.6%) | Prompt edit |
| F4: Time anchoring strategy | `text2sql.py:TEXT2SQL_SYSTEM` + FEW_SHOTS | **+15 EX** (78.9%) | Prompt edit |
| F4b: MAX subquery vs year param | `text2sql.py:FEW_SHOTS` | **+5 EX** (81.4%) | Prompt edit |

---

## User Stories

1. **As a QA engineer**, I want the evaluation harness to correctly execute gold SQL with all parameters (`%(uid)s`, `%(year)s`), so that EX measures true SQL correctness not harness bugs.

2. **As a QA engineer**, I want the router to use the configured `gemini-3.1-flash-lite` model for routing, so that routing accuracy reflects the intended model.

3. **As a prompt engineer**, I want the system prompt to require `period_year` and `period_month` in all monthly table queries, so that generated SQL matches gold SQL column sets.

4. **As a prompt engineer**, I want the prompt to teach "latest available period" anchoring (`ORDER BY period_year DESC, period_month DESC LIMIT 1`) instead of `CURRENT_DATE`, so that generated SQL matches gold SQL time anchoring.

5. **As a prompt engineer**, I want the prompt to use `MAX()` subqueries for "latest year" instead of `%(year)s` parameter, so that generated SQL matches gold SQL for relative time comparisons.

6. **As a product owner**, I want EX ≥ 80% on the 204-question benchmark, so that the Text2SQL feature meets production quality gates.

---

## Implementation Decisions

### Module: `ai-service/test_v2/text2sql/run_unified_eval.py`

**F1: Router Model Tag Fix**
- **Seam**: `GeminiKeyPool._get_model_for_tag()` method
- **Change**: Add `"rewrite_route"` to the tuple that maps to `self._route_model` (gemini-3.1-flash-lite)
- **Rationale**: The router calls `llm_complete(tag="rewrite_route")` but current logic only matches `("route", "rewrite", "smart_title", "summarize")`. The tag `"rewrite_route"` falls through to `else` → uses `gemini-3.5-flash-lite`.

**F2: Gold SQL Year Parameter Fix**
- **Seam**: `execute_gold_sql()` function (lines 709-728)
- **Change**: Add `sql = sql.replace("%(year)s", str(date.today().year))` after uid replacement
- **Rationale**: Production `run_hrm_query()` passes `{"uid": user_id, "year": date.today().year}` to execute. The gold SQL executor must mirror this. Currently 13/204 questions have `%(year)s` → empty gold_rows → false EX failures.

### Module: `ai-service/src/sql/text2sql.py`

**F3: Mandatory Context Columns**
- **Seam**: `TEXT2SQL_SYSTEM` (lines 6-18) + `FEW_SHOTS` (lines 20-199)
- **Changes**:
  1. Add rule: "Mọi truy vấn `monthly_timesheets`, `payrolls`, `attendances` PHẢI chọn `period_year`, `period_month` (hoặc `work_date` cho attendances) để cung cấp ngữ cảnh thời gian."
  2. Update all FEW_SHOTS examples for monthly tables to include `period_year` in SELECT (Vd2, Vd3, Vd5, Vd8, Vd15-Vd20).
  3. Add Vd3-style example to Vd2, Vd5, Vd6 showing `period_year` column.

**F4: Time Anchoring Strategy**
- **Seam**: `TEXT2SQL_SYSTEM` + `FEW_SHOTS`
- **Changes**:
  1. Add rule: "KHI hỏi 'tháng này / kỳ này / gần nhất / năm nay': KHÔNG dùng `CURRENT_DATE` / `EXTRACT(YEAR FROM CURRENT_DATE)`. DÙNG: `ORDER BY period_year DESC, period_month DESC LIMIT 1` (monthly_timesheets/payrolls) hoặc `ORDER BY work_date DESC LIMIT 1` (attendances/leave_requests)."
  2. Update Vd3, Vd8 to be canonical "latest period" pattern.
  3. Update Vd15-Vd20 to use `ORDER BY ... DESC LIMIT 1` instead of `CURRENT_DATE`-based CTEs for "latest" queries.
  4. Keep `CURRENT_DATE` only for explicit "today / hôm nay" questions (e.g., Vd13 tenure calculation).

**F4b: MAX Subquery for Latest Year**
- **Seam**: `FEW_SHOTS`
- **Changes**:
  1. Add rule: "KHI cần 'năm gần nhất / năm mới nhất': DÙNG subquery `period_year = (SELECT MAX(period_year) FROM table WHERE user_id = %(uid)s)`. KHÔNG dùng `%(year)s` trừ khi câu hỏi rõ 'năm 2026'."
  2. Add new few-shot Vd21 showing MAX subquery pattern for payrolls/monthly_timesheets.
  3. Update Vd5, Vd6, Vd7 to use MAX subquery instead of `%(year)s` for "latest year" semantics.

---

## Testing Decisions

### Unit Tests (Existing Seams)
- **`run_unified_eval.py:execute_gold_sql()`**: Add test with `%(year)s` parameter → verifies gold_rows non-empty.
- **`run_unified_eval.py:_get_model_for_tag()`**: Add test with tag `"rewrite_route"` → verifies returns `gemini-3.1-flash-lite`.
- **`text2sql.py:build_text2sql_prompt()`**: Snapshot test on system prompt + few-shots → catches prompt regressions.

### Integration Tests (Evaluation Harness)
- **Full 204-question run**: After all fixes, EX ≥ 80% on `db_only_questions.json`.
- **Per-check-type targets**:
  - `single_number`: ≥ 75% (currently 62.3%)
  - `non_empty`: ≥ 70% (currently 54.7%)
  - `multi_row`: ≥ 70% (currently 53.7%)
  - `two_period`: ≥ 70% (currently 54.5%)
  - `cross_check`: ≥ 50% (currently 0%)

### Regression Tests
- **Router accuracy**: Must stay ≥ 95% (currently 95.1%).
- **Valid SQL rate**: Must stay 100%.
- **Latency**: No significant increase (>20%).

---

## Out of Scope

- Changing the LLM model (staying with Gemini 3.5 Flash Lite for SQL generation).
- Modifying the schema allowlist or validator logic.
- Adding new tables or columns to the database.
- Changing the evaluation metric definitions (SPIDER/BIRD standard).
- Multi-turn conversation support (single-turn only).
- DOC_ONLY or HYBRID routing evaluation (DB_ONLY only).

---

## Further Notes

### Dependencies Between Fixes
- F1 and F2 are **independent** and can be applied immediately.
- F3, F4, F4b are **prompt changes** that should be applied together and tested as a batch.
- F4 (time anchoring) requires F3 (context columns) to be effective — gold SQL includes `period_year` in results.

### Prompt Versioning
- Tag the prompt version in `TEXT2SQL_SYSTEM` header: `TEXT2SQL_SYSTEM = """v2.1 - ...`
- Keep FEW_SHOTS versioned separately for easy diffing.

### Risk Mitigation
- F2 (gold SQL year param) is **zero-risk** — only fixes harness bug.
- F3-F4b are **prompt changes** — test on 20-question subset first before full 204 run.
- If EX drops after prompt changes, revert to v2.0 and iterate.

### Expected Timeline
| Phase | Tasks | Duration |
|-------|-------|----------|
| Immediate | F1, F2 | 15 min |
| Prompt v2.1 | F3, F4, F4b | 30 min |
| Validation | Subset test (20 Q) | 10 min |
| Full Eval | 204 Q run | ~20 min |
| **Total** | | **~75 min** |

### Files to Modify
1. `ai-service/test_v2/text2sql/run_unified_eval.py` — F1, F2
2. `ai-service/src/sql/text2sql.py` — F3, F4, F4b

No new files, no schema changes, no API changes.