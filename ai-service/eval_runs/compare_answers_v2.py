import json, sys, re, unicodedata
sys.stdout.reconfigure(encoding='utf-8')

def extract_digit_sequences(text):
    sequences = []
    for m in re.finditer(r'\d[\d.,]*\d|\d', text):
        digits = re.sub(r'[^0-9]', '', m.group())
        if digits:
            sequences.append(digits)
    return sequences

def extract_key_facts(ground_truth):
    """Extract key factual elements from ground truth"""
    facts = {}

    # Extract numbers with context
    for m in re.finditer(r'([A-Za-z_ ]+?)[:\s]+([0-9.,]+)', ground_truth):
        key = m.group(1).strip().lower()
        val = m.group(2).strip()
        facts[key] = val

    # Extract dates
    for m in re.finditer(r'(\d{4}-\d{2}-\d{2})', ground_truth):
        facts['date'] = m.group(1)

    # Extract times
    for m in re.finditer(r'(\d{2}:\d{2}:\d{2})', ground_truth):
        facts['time'] = m.group(1)

    # Extract emails
    for m in re.finditer(r'([\w.-]+@[\w.-]+\.\w+)', ground_truth):
        facts['email'] = m.group(1)

    # Extract standalone numbers
    for m in re.finditer(r'\b(\d+(?:[.,]\d+)?)\b', ground_truth):
        num = m.group(1)
        # Try to find context before the number
        start = max(0, m.start() - 30)
        context = ground_truth[start:m.start()].strip().lower()
        if context:
            facts[context] = num

    return facts

def check_answer_match(ground_truth, chatbot_answer):
    """Check if chatbot answer contains the key facts from ground truth"""
    gt_facts = extract_key_facts(ground_truth)
    if not gt_facts:
        # Fallback: check if GT is substring
        return ground_truth.lower() in chatbot_answer.lower()

    text_lower = chatbot_answer.lower()
    matched = 0
    total = len(gt_facts)

    for key, expected_val in gt_facts.items():
        expected_str = str(expected_val).lower()

        # Check boolean
        if expected_str in ('true', 'false'):
            if expected_str == 'true':
                if any(w in text_lower for w in ['true', 'active', 'hiệu lực', 'đang hoạt động', 'có', 'yes', 'có hiệu lực', 'đang hiệu lực']):
                    matched += 1
                    continue
            else:
                if any(w in text_lower for w in ['false', 'inactive', 'không hoạt động', 'không', 'no', 'chưa', 'không hiệu lực']):
                    matched += 1
                    continue

        # Check status
        if expected_str in ('accepted', 'rejected', 'pending', 'draft', 'approved', 'paid'):
            if expected_str in text_lower:
                matched += 1
                continue

        # Check date
        if re.match(r'\d{4}-\d{2}-\d{2}', expected_str):
            y, m, d = expected_str.split('-')
            if f'{d}/{m}/{y}' in text_lower or f'{d}/{m}/{y[2:]}' in text_lower:
                matched += 1
                continue
            if expected_str in text_lower:
                matched += 1
                continue

        # Check time
        if re.match(r'\d{2}:\d{2}', expected_str):
            if expected_str[:5] in text_lower:
                matched += 1
                continue

        # Check numeric with Vietnamese formatting
        expected_digits = re.sub(r'[^0-9]', '', expected_str)
        if expected_digits:
            text_sequences = []
            for m in re.finditer(r'\d[\d.,]*\d|\d', chatbot_answer):
                digits = re.sub(r'[^0-9]', '', m.group())
                if digits:
                    text_sequences.append(digits)

            for seq in text_sequences:
                if expected_digits in seq:
                    matched += 1
                    break
            else:
                # Try float comparison
                try:
                    expected_num = float(expected_val)
                    for m in re.finditer(r'\b\d[\d.,]*\d\b|\b\d\b', text_lower):
                        num_str = m.group()
                        vietnamese = num_str.replace('.', '').replace(',', '.')
                        standard = num_str.replace(',', '')
                        for variant in [vietnamese, standard]:
                            try:
                                val = float(variant)
                                if abs(val - expected_num) < 0.01:
                                    matched += 1
                                    break
                                if expected_num > 100 and abs(val - expected_num) / expected_num < 0.01:
                                    matched += 1
                                    break
                            except:
                                pass
                except:
                    pass
            continue

        # String containment
        if expected_val.lower() in text_lower:
            matched += 1
            continue

    # Consider match if >= 70% of facts are present
    return matched / total >= 0.7 if total > 0 else False

with open('answer_comparison_204q.json', 'r', encoding='utf-8') as f:
    results = json.load(f)

# Compare each answer
for r in results:
    gt = r['ground_truth_answer']
    chatbot = r['chatbot_answer']
    matched = check_answer_match(gt, chatbot)
    r['verdict'] = 'TIE' if matched else 'DATASET'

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

# Show breakdown by check_type
for ct in ['single_number', 'non_empty', 'multi_row', 'two_period', 'cross_check']:
    subset = [r for r in results if r['check_type'] == ct]
    v = {}
    for r in subset:
        v[r['verdict']] = v.get(r['verdict'], 0) + 1
    print(f'{ct} (n={len(subset)}): {v}')

# Show some examples
print("\n=== Sample TIE cases ===")
for r in results:
    if r['verdict'] == 'TIE':
        print(f"{r['question_id']} [{r['check_type']}]")
        print(f"  GT: {r['ground_truth_answer'][:80]}...")
        print(f"  Bot: {r['chatbot_answer'][:80]}...")
        print()
        break

print("=== Sample DATASET cases ===")
for r in results:
    if r['verdict'] == 'DATASET':
        print(f"{r['question_id']} [{r['check_type']}]")
        print(f"  GT: {r['ground_truth_answer'][:80]}...")
        print(f"  Bot: {r['chatbot_answer'][:80]}...")
        print()
        break