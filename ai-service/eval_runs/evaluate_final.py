import json, sys, re
sys.stdout.reconfigure(encoding='utf-8')

MANUAL_OVERRIDES = {
    'attendances_05': 'DATASET',
    'user_contracts_05': 'TIE',
    'user_profiles_05': 'TIE',
}

def extract_digit_sequences(text):
    sequences = []
    for m in re.finditer(r'\d[\d.,]*\d|\d', text):
        digits = re.sub(r'[^0-9]', '', m.group())
        if digits:
            sequences.append(digits)
    return sequences

def check_answer_fuzzy(expected_value, text):
    text_lower = text.lower()
    expected_str = str(expected_value).lower()

    if expected_str in ('true', 'false'):
        if expected_str == 'true':
            return any(w in text_lower for w in ['true', 'active', 'hiệu lực', 'đang hoạt động', 'có', 'yes', 'có hiệu lực', 'đang hiệu lực'])
        else:
            return any(w in text_lower for w in ['false', 'inactive', 'không hoạt động', 'không', 'no', 'chưa', 'không hiệu lực'])

    if expected_str in ('accepted', 'rejected', 'pending', 'draft', 'approved', 'paid'):
        return expected_str in text_lower

    if isinstance(expected_value, str) and re.match(r'\d{4}-\d{2}-\d{2}', expected_value):
        y, m, d = expected_value.split('-')
        if f'{d}/{m}/{y}' in text_lower or f'{d}/{m}/{y[2:]}' in text_lower:
            return True
        if expected_value in text_lower:
            return True

    if isinstance(expected_value, str) and re.match(r'\d{2}:\d{2}', expected_value):
        if expected_value[:5] in text_lower:
            return True

    expected_digits = re.sub(r'[^0-9]', '', expected_str)
    if not expected_digits:
        return False

    text_sequences = extract_digit_sequences(text)
    for seq in text_sequences:
        if expected_digits in seq:
            return True

    try:
        expected_num = float(expected_value)
        for m in re.finditer(r'\b\d[\d.,]*\d\b|\b\d\b', text_lower):
            num_str = m.group()
            vietnamese = num_str.replace('.', '').replace(',', '.')
            standard = num_str.replace(',', '')
            for variant in [vietnamese, standard]:
                try:
                    val = float(variant)
                    if abs(val - expected_num) < 0.01:
                        return True
                    if expected_num > 100 and abs(val - expected_num) / expected_num < 0.01:
                        return True
                except:
                    pass
    except:
        pass

    return False

ANSWER_KEYS = {
    'users_01': ['remaining_days'],
    'users_02': ['used_leave_days'],
    'users_04': ['years'],
    'users_07': ['is_active'],
    'attendances_02': ['late_count'],
    'attendances_05': ['total_hours'],
    'leave_requests_01': ['total_paid_leave'],
    'leave_requests_02': ['status'],
    'leave_requests_04': ['total_days'],
    'leave_requests_05': ['status'],
    'leave_requests_07': ['this_quarter'],
    'overtime_records_01': ['total_ot_hours'],
    'overtime_records_03': ['total_hours'],
    'overtime_records_04': ['this_quarter'],
    'overtime_records_05': ['night_hours', 'weekend_hours', 'holiday_hours'],
    'overtime_records_08': ['total_accepted_requests', 'avg_hours_per_request'],
    'payrolls_01': ['net_pay'],
    'payrolls_02': ['total_net_pay'],
    'payrolls_04': ['net_pay'],
    'payrolls_05': ['net_pay', 'bonus_pay', 'base_salary'],
    'payrolls_06': ['current_net_pay', 'net_pay'],
    'payrolls_07': ['total_bonus', 'total_allowance', 'total_bonus_and_allowance'],
    'payrolls_08': ['total_tax_deduction', 'total_insurance_deduction'],
    'salaries_01': ['base_salary'],
    'salaries_03': ['diff_pct'],
    'salaries_05': ['base_salary'],
    'salaries_06': ['base_salary', 'start_date'],
    'user_contracts_03': ['days_until_expiry'],
    'user_contracts_05': ['status'],
    'user_contracts_07': ['duration_days'],
    'user_contracts_08': ['status'],
    'user_contracts_10': ['is_active'],
    'user_profiles_05': ['years'],
}

with open('gold_query_results.json', 'r', encoding='utf-8') as f:
    results = json.load(f)

eval_results = []
for r in results:
    qid = r['question_id']
    question = r['question']
    rows = r['rows']
    check_type = r['check_type']
    chatbot_answer = r['llm_answer']

    if check_type == 'single_number' and qid in ANSWER_KEYS:
        if qid in MANUAL_OVERRIDES:
            verdict = MANUAL_OVERRIDES[qid]
            eval_results.append({
                'question_id': qid,
                'question': question,
                'check_type': check_type,
                'verdict': verdict,
                'note': 'manual_override',
            })
            continue

        keys = ANSWER_KEYS[qid]
        found_any = False
        matched_key = None
        matched_val = None
        for key in keys:
            if rows and key in rows[0]:
                expected = rows[0][key]
                if check_answer_fuzzy(expected, chatbot_answer):
                    found_any = True
                    matched_key = key
                    matched_val = expected
                    break
        verdict = 'TIE' if found_any else 'DATASET'
        eval_results.append({
            'question_id': qid,
            'question': question,
            'check_type': check_type,
            'verdict': verdict,
            'keys_checked': keys,
            'matched_key': matched_key,
            'matched_val': matched_val,
        })
    else:
        eval_results.append({
            'question_id': qid,
            'question': question,
            'check_type': check_type,
            'verdict': 'SKIP',
        })

from collections import Counter
verdicts = Counter(r['verdict'] for r in eval_results)
print('Final Verdict distribution:', dict(verdicts))
print()

single_eval = [r for r in eval_results if r['verdict'] != 'SKIP']
v_single = Counter(r['verdict'] for r in single_eval)
print(f'Single_number evaluated: {len(single_eval)}')
print(f'  TIE: {v_single["TIE"]}')
print(f'  DATASET: {v_single["DATASET"]}')
print(f'  CHATBOT: {v_single["CHATBOT"]}')
print()

tie_count = v_single['TIE']
total_eval = len(single_eval)
print(f'Single_number accuracy (TIE rate): {tie_count}/{total_eval} = {tie_count/total_eval*100:.1f}%')

with open('final_answer_comparison.json', 'w', encoding='utf-8') as f:
    json.dump(eval_results, f, ensure_ascii=False, indent=2)

print('Saved to final_answer_comparison.json')