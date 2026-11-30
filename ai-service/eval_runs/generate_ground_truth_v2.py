import json, sys, re
sys.stdout.reconfigure(encoding='utf-8')

# Define the correct answer column for each question
ANSWER_COLUMNS = {
    'users_01': 'remaining_days',
    'users_02': 'used_leave_days',
    'users_04': 'years',
    'users_07': 'is_active',
    'attendances_02': 'late_count',
    'attendances_05': 'total_hours',
    'leave_requests_01': 'total_paid_leave',
    'leave_requests_02': 'status',
    'leave_requests_04': 'total_days',
    'leave_requests_05': 'status',
    'leave_requests_07': 'this_quarter',
    'overtime_records_01': 'total_ot_hours',
    'overtime_records_03': 'total_hours',
    'overtime_records_04': 'this_quarter',
    'overtime_records_05': ['night_hours', 'weekend_hours', 'holiday_hours'],
    'overtime_records_08': ['total_accepted_requests', 'avg_hours_per_request'],
    'payrolls_01': 'net_pay',
    'payrolls_02': 'total_net_pay',
    'payrolls_04': 'net_pay',
    'payrolls_05': ['net_pay', 'bonus_pay', 'base_salary'],
    'payrolls_06': ['current_net_pay', 'net_pay'],
    'payrolls_07': ['total_bonus', 'total_allowance', 'total_bonus_and_allowance'],
    'payrolls_08': ['total_tax_deduction', 'total_insurance_deduction'],
    'salaries_01': 'base_salary',
    'salaries_03': 'diff_pct',
    'salaries_05': 'base_salary',
    'salaries_06': ['base_salary', 'start_date'],
    'user_contracts_03': 'days_until_expiry',
    'user_contracts_05': 'status',
    'user_contracts_07': 'duration_days',
    'user_contracts_08': 'status',
    'user_contracts_10': 'is_active',
    'user_profiles_05': 'years',
}

def generate_ground_truth_answer(question, rows, check_type, question_id):
    """Generate a natural language answer from query results"""
    if not rows:
        return "Chưa có dữ liệu."

    if check_type == 'single_number' and question_id in ANSWER_COLUMNS:
        cols = ANSWER_COLUMNS[question_id]
        if isinstance(cols, list):
            # Multiple columns - format all
            parts = []
            for col in cols:
                if col in rows[0]:
                    parts.append(f"{col}: {rows[0][col]}")
            return "; ".join(parts)
        elif cols in rows[0]:
            return str(rows[0][cols])
        # Fallback: first numeric
        for k, v in rows[0].items():
            if isinstance(v, (int, float)):
                return str(v)
        return str(list(rows[0].values())[0])

    elif check_type == 'non_empty':
        # Single row with multiple columns
        row = rows[0]
        parts = []
        for k, v in row.items():
            if v is not None:
                label = k.replace('_', ' ').title()
                parts.append(f"{label}: {v}")
        return "; ".join(parts) if parts else "Có dữ liệu."

    elif check_type == 'multi_row':
        if len(rows) == 1:
            return generate_ground_truth_answer(question, rows, 'non_empty', question_id)
        summary = f"Có {len(rows)} bản ghi:"
        for i, row in enumerate(rows[:5]):
            row_str = ", ".join(f"{k}={v}" for k, v in row.items() if v is not None)
            summary += f" [{i+1}] {row_str};"
        if len(rows) > 5:
            summary += f" ... và {len(rows)-5} dòng khác."
        return summary

    elif check_type == 'two_period':
        if len(rows) == 1:
            row = rows[0]
            if 'this_month' in row and 'last_month' in row:
                return f"Tháng này: {row['this_month']}, Tháng trước: {row['last_month']}"
            if 'this_quarter' in row and 'last_quarter' in row:
                return f"Quý này: {row['this_quarter']}, Quý trước: {row['last_quarter']}"
            if 'this_year' in row and 'last_year' in row:
                return f"Năm nay: {row['this_year']}, Năm ngoái: {row['last_year']}"
            if 'gio_nam_nay' in row and 'gio_nam_ngoai' in row:
                return f"Năm nay: {row['gio_nam_nay']}, Năm ngoái: {row['gio_nam_ngoai']}, Chênh lệch: {row.get('chenh_lech_gio', 'N/A')}"
        return generate_ground_truth_answer(question, rows, 'multi_row', question_id)

    elif check_type == 'cross_check':
        summary = f"Đối chiếu {len(rows)} kỳ:"
        for row in rows[:5]:
            row_str = ", ".join(f"{k}={v}" for k, v in row.items() if v is not None)
            summary += f" {row_str};"
        return summary

    return str(rows)

with open('gold_query_results.json', 'r', encoding='utf-8') as f:
    results = json.load(f)

# Generate ground truth answers for all 204 questions
output = []
for r in results:
    qid = r['question_id']
    question = r['question']
    rows = r['rows']
    check_type = r['check_type']
    gold_sql = r['gold_sql']
    chatbot_answer = r['llm_answer']

    ground_truth = generate_ground_truth_answer(question, rows, check_type, qid)

    output.append({
        'question_id': qid,
        'question': question,
        'check_type': check_type,
        'gold_sql': gold_sql,
        'gold_rows': rows,
        'gold_row_count': len(rows),
        'ground_truth_answer': ground_truth,
        'chatbot_answer': chatbot_answer
    })

# Save to JSON
with open('answer_comparison_204q.json', 'w', encoding='utf-8') as f:
    json.dump(output, f, ensure_ascii=False, indent=2)

print(f"Generated ground truth answers for {len(output)} questions")
print(f"Saved to answer_comparison_204q.json")

# Show sample
for item in output[:10]:
    print(f"\n{item['question_id']}: {item['question'][:60]}...")
    print(f"  Ground Truth: {item['ground_truth_answer'][:100]}...")
    print(f"  Chatbot: {item['chatbot_answer'][:100]}...")