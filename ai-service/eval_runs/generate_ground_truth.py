import json, sys, re, unicodedata
sys.stdout.reconfigure(encoding='utf-8')

def generate_ground_truth_answer(question, rows, check_type):
    """Generate a natural language answer from query results"""
    if not rows:
        return "Chưa có dữ liệu."

    if check_type == 'single_number':
        # For single number questions, extract the key value
        row = rows[0]
        # Find the most relevant numeric column
        for k, v in row.items():
            if isinstance(v, (int, float)) and k not in ('user_id',):
                if 'remaining' in k.lower() or 'total' in k.lower() or 'count' in k.lower() or 'hours' in k.lower() or 'days' in k.lower() or 'net' in k.lower() or 'pay' in k.lower() or 'salary' in k.lower() or 'years' in k.lower() or 'months' in k.lower() or 'diff' in k.lower() or 'duration' in k.lower() or 'bonus' in k.lower() or 'allowance' in k.lower() or 'tax' in k.lower() or 'insurance' in k.lower() or 'deduction' in k.lower():
                    return str(v)
        # Fallback: first numeric value
        for k, v in row.items():
            if isinstance(v, (int, float)):
                return str(v)
        return str(list(row.values())[0])

    elif check_type == 'non_empty':
        # Single row with multiple columns - format as summary
        row = rows[0]
        parts = []
        for k, v in row.items():
            if v is not None:
                # Translate column names to Vietnamese
                label = k.replace('_', ' ').title()
                parts.append(f"{label}: {v}")
        return "; ".join(parts) if parts else "Có dữ liệu."

    elif check_type == 'multi_row':
        # Multiple rows - summarize
        if len(rows) == 1:
            return generate_ground_truth_answer(question, rows, 'non_empty')
        summary = f"Có {len(rows)} bản ghi:"
        for i, row in enumerate(rows[:5]):
            row_str = ", ".join(f"{k}={v}" for k, v in row.items() if v is not None)
            summary += f" [{i+1}] {row_str};"
        if len(rows) > 5:
            summary += f" ... và {len(rows)-5} dòng khác."
        return summary

    elif check_type == 'two_period':
        # Comparison between two periods
        if len(rows) == 1:
            row = rows[0]
            if 'this_month' in row and 'last_month' in row:
                return f"Tháng này: {row['this_month']}, Tháng trước: {row['last_month']}"
            if 'this_quarter' in row and 'last_quarter' in row:
                return f"Quý này: {row['this_quarter']}, Quý trước: {row['last_quarter']}"
            if 'this_year' in row and 'last_year' in row:
                return f"Năm nay: {row['this_year']}, Năm ngoái: {row['last_year']}"
        return generate_ground_truth_answer(question, rows, 'multi_row')

    elif check_type == 'cross_check':
        # Cross-table verification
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

    ground_truth = generate_ground_truth_answer(question, rows, check_type)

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
for item in output[:5]:
    print(f"\n{item['question_id']}: {item['question'][:60]}...")
    print(f"  Ground Truth: {item['ground_truth_answer'][:100]}...")
    print(f"  Chatbot: {item['chatbot_answer'][:100]}...")