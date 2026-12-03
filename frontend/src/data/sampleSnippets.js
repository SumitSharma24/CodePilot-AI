export const SAMPLE_SNIPPETS = [
  {
    id: "multi-bug-analyzer",
    label: "Multi-Bug Analyzer (Off-by-One + Logic + Init)",
    filename: "analyze_numbers.py",
    code: `def analyze_numbers(numbers):
    total = 0
    largest = 0
    for i in range(len(numbers) + 1):
        num = numbers[i]
        total += num
        if num < largest:
            largest = num
    avg = total / len(numbers) - 1
    return largest, avg
`,
  },
  {
    id: "empty-list-division",
    label: "Average (Empty List & ZeroDivisionError)",
    filename: "average_metrics.py",
    code: `def calculate_average(numbers):
    total = sum(numbers)
    return total / len(numbers)

def safe_ratio(a, b):
    return a / b
`,
  },
  {
    id: "syntax-error",
    label: "Syntax Error & Comparison Typo",
    filename: "grade_checker.py",
    code: `def check_grade(score)
    if score = 100:
        return "Perfect"
    elif score >= 60:
        return "Pass"
    else:
        return "Needs Improvement"
`,
  },
  {
    id: "mutable-default-bare-except",
    label: "Mutable Default + Bare Except + None Check",
    filename: "user_cache.py",
    code: `def append_tag(tag, tags=[]):
    if tag == None:
        return tags
    try:
        tags.append(tag.strip())
    except:
        pass
    return tags
`,
  },
  {
    id: "infinite-loop-nested",
    label: "Infinite Loop & Nested Optimization",
    filename: "pair_finder.py",
    code: `def find_duplicate_pairs(items):
    pairs = []
    for i in range(len(items)):
        for j in range(len(items)):
            if i != j and items[i] == items[j]:
                pairs.append((i, j))
    return pairs

def background_worker():
    while True:
        status = "polling"
`,
  },
  {
    id: "clean-fibonacci",
    label: "Clean Valid Python Code",
    filename: "fibonacci.py",
    code: `def fibonacci(n: int) -> list[int]:
    if n <= 0:
        return []
    seq = [0, 1]
    while len(seq) < n:
        seq.append(seq[-1] + seq[-2])
    return seq[:n]
`,
  },
];
