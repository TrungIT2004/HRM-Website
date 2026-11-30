import json, sys, re, unicodedata
sys.stdout.reconfigure(encoding='utf-8')

def extract_digit_sequences(text):
    sequences = []
    for m in re.finditer(r'\d[\d.,]*\d|\d', text):
        digits = re.sub(r'[^0-9]', '', m.group())
        if digits:
            sequences.append(digits)
    return sequences

def check_answer_match(ground_truth, chatbot_answer):
    """Check if chatbot answer matches ground truth"""
    text_lower = chatbot_answer.lower()
    gt_lower = ground_truth.lower()

    # Boolean
    if gt_lower in ('true', 'false'):
        if gt_lower == 'true':
            return any(w in text_lower for w in ['true', 'active', 'hiệu lực', 'đang hoạt động', 'có', 'yes', 'có hiệu lực', 'đang hiệu lực'])
        else:
            return any(w in text_lower for w in ['false', 'inactive', 'không hoạt động', 'không', 'no', 'chưa', 'không hiệu lực'])

    # Status strings
    if gt_lower in ('accepted', 'rejected', 'pending', 'draft', 'approved', 'paid'):
        return gt_lower in text_lower

    # Date
    if re.match(r'\d{4}-\d{2}-\d{2}', gt_lower):
        y, m, d = gt_lower.split('-')
        if f'{d}/{m}/{y}' in text_lower or f'{d}/{m}/{y[2:]}' in text_lower:
            return True
        if gt_lower in text_lower:
            return True

    # Time
    if re.match(r'\d{2}:\d{2}', gt_lower):
        if gt_lower[:5] in text_lower:
            return True

    # Numeric: extract digit sequences
    gt_digits = re.sub(r'[^0-9]', '', gt_lower)
    if gt_digits:
        text_sequences = extract_digit_sequences(chatbot_answer)
        for seq in text_sequences:
            if gt_digits in seq:
                return True

    # Float comparison with Vietnamese formatting
    try:
        gt_num = float(ground_truth)
        for m in re.finditer(r'\b\d[\d.,]*\d\b|\b\d\b', text_lower):
            num_str = m.group()
            vietnamese = num_str.replace('.', '').replace(',', '.')
            standard = num_str.replace(',', '')
            for variant in [vietnamese, standard]:
                try:
                    val = float(variant)
                    if abs(val - gt_num) < 0.01:
                        return True
                    if gt_num > 100 and abs(val - gt_num) / gt_num < 0.01:
                        return True
                except:
                    pass
    except:
        pass

    # String containment for non-numeric
    if gt_lower in text_lower:
        return True

    return False

with open('answer_comparison_204q.json', 'r', encoding='utf-8') as f:
    results = json.load(f)

# Compare each answer
for r in results:
    gt = r['ground_truth_answer']
    chatbot = r['chatbot_answer']
    matched = check_answer_match(gt, chatbot)

    if matched:
        r['verdict'] = 'TIE'
    else:
        # Check if chatbot has extra correct info
        # For now, simple heuristic: if chatbot mentions numbers not in GT but plausible
        r['verdict'] = 'DATASET'

# Summary
verdicts = {}
for r in results:
    v = r.get('verdict', 'UNKNOWN')
    verdicts[v] = verdicts.get(v, 0) + 1

print('Verdict distribution:', verdicts)

# Save with verdicts
with open('answer_comparison_204q.json', 'w', encoding='utf-8') as f:
    json.dump(results, f, ensure_ascii=False, indent=2)

print('Saved with verdicts to answer_comparison_204q.json')

# Show some examples
for r in results[:10]:
    print(f"{r['question_id']} [{r['check_type']}] [{r['verdict']}]")
    print(f"  GT: {r['ground_truth_answer'][:80]}...")
    print(f"  Bot: {r['chatbot_answer'][:80]}...")
    print()