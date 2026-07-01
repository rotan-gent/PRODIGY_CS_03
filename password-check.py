import re
from datetime import datetime
from pathlib import Path

# -------------------------------------------------
# 1. LOAD ROCKYOU.TXT - frequency weighted
# -------------------------------------------------
def load_rockyou(path="rockyou.txt", max_words=1_000_000):
    """
    Load rockyou.txt as frequency dict.
    Line 1 = rank 1 = most common = weakest.
    Caps at max_words to avoid RAM issues.
    """
    frequency = {}
    try:
        with open(path, 'r', encoding='latin-1', errors='ignore') as f:
            for rank, line in enumerate(f, 1):
                word = line.strip()
                if word and rank <= max_words:
                    frequency[word] = rank
                elif rank > max_words:
                    break
    except FileNotFoundError:
        print("⚠️ rockyou.txt not found. Using small fallback list.")
        # Fallback so code still runs
        frequency = {
            "password": 1, "123456": 2, "dragon": 9000,
            "monkey": 10000, "summer": 50000, "giraffe": 500000
        }

    print(f"✅ Loaded {len(frequency):,} passwords from rockyou.txt")
    return frequency

FREQUENCY = load_rockyou() # Change path if needed: load_rockyou("/path/to/rockyou.txt")
COMMON_WORDS = set(FREQUENCY.keys())

# -------------------------------------------------
# 2. LEET NORMALIZATION
# -------------------------------------------------
LEET_MAP = str.maketrans({
    "@": "a", "$": "s", "0": "o", "1": "l", "3": "e",
    "5": "s", "7": "t", "!": "", "#": ""
})

def normalize(pw):
    return pw.lower().translate(LEET_MAP)

# -------------------------------------------------
# 3. MANGLED VARIANTS - REAL ATTACK MODEL
# -------------------------------------------------
def generate_manglings(word):
    caps = word.capitalize()
    return {
        word, word + "1", word + "123", word + "!",
        caps, caps + "1", caps + "123", caps + "!",
        word + "2024", word + "2025", caps + "2024",
        word + "01", word + "12", word + "!!",
        "!" + word, "1" + word, word + word # duplicate
    }

def matches_mangling(pw):
    p = pw.lower()
    norm = normalize(pw)
    # Check both raw and normalized against manglings
    for w in COMMON_WORDS:
        mangled = generate_manglings(w)
        if p in mangled or norm in mangled:
            return True, w
    return False, None

# -------------------------------------------------
# 4. CONTEXT MODEL
# -------------------------------------------------
def context_tokens():
    year = str(datetime.utcnow().year)
    return {"summer", "winter", "spring", "autumn", year, f"summer{year}", f"winter{year}"}

def has_context(pw):
    return any(t in pw.lower() for t in context_tokens())

# -------------------------------------------------
# 5. PATTERN DETECTION
# -------------------------------------------------
def has_keyboard(pw):
    return any(k in pw.lower() for k in ["qwerty", "asdf", "zxcv", "1234", "4321"])

def has_sequence(pw):
    p = pw.lower()
    return ("1234" in p or "4321" in p or "abcd" in p or "dcba" in p or
            "1357" in p or "8642" in p)

def has_repetition(pw):
    return re.search(r"(.)\1\1", pw) is not None

# -------------------------------------------------
# 6. COMPOSITION MODEL
# -------------------------------------------------
def is_word_year_symbol(pw):
    return re.match(r"^[a-zA-Z]+20\d{2}[!@#$%^&*]?$", pw) is not None

# -------------------------------------------------
# 7. PERSONAL INFO MODEL - SIMULATED
# -------------------------------------------------
def is_personal_info(pw):
    known_user_context = {"india", "delhi", "family", "pet", "dog", "cat"}
    return any(w in pw.lower() for w in known_user_context)

# -------------------------------------------------
# 8. ATTACK RANK MODEL - CORE
# -------------------------------------------------
def guess_rank(pw):
    p = pw.lower()
    rank = 10**15 # start extremely hard

    # 1. exact password lists - use frequency rank directly
    if p in FREQUENCY:
        rank = min(rank, FREQUENCY[p] * 10) # *10 because attackers try faster than 1/sec

    # 2. mangling attack - very common
    is_mangle, base_word = matches_mangling(pw)
    if is_mangle:
        base_rank = FREQUENCY.get(base_word, 10**6)
        rank = min(rank, base_rank * 100) # mangling = ~100x harder than base

    # 3. composition templates
    if is_word_year_symbol(pw):
        rank = min(rank, 10**6)

    # 4. context attack
    if has_context(pw):
        rank = min(rank, 10**6)

    # 5. keyboard patterns
    if has_keyboard(pw):
        rank = min(rank, 10**7)

    # 6. sequences
    if has_sequence(pw):
        rank = min(rank, 10**7)

    # 7. repetition
    if has_repetition(pw):
        rank = min(rank, 10**6)

    # 8. personal info bias
    if is_personal_info(pw):
        rank = min(rank, 10**5)

    # 9. passphrase bonus
    if len(re.split(r"[^\w]+", pw)) >= 4: # 4+ words
        rank *= 1000

    # 10. length modifier
    if len(pw) < 8:
        rank = min(rank, 10**4)
    elif len(pw) >= 16:
        rank *= 100
    elif len(pw) >= 12:
        rank *= 10

    return int(rank)

# -------------------------------------------------
# 9. CLASSIFICATION
# -------------------------------------------------
def classify(rank):
    if rank < 10**4:
        return "❌ instantly guessable"
    elif rank < 10**6:
        return "⚠️ weak (mangling/dictionary attack)"
    elif rank < 10**8:
        return "🟡 moderate"
    elif rank < 10**11:
        return "🟢 strong"
    else:
        return "🔐 very strong (resistant to smart guessing)"

# -------------------------------------------------
# 10. MAIN
# -------------------------------------------------
def evaluate_password(pw):
    print("\n🔐 PASSWORD ANALYSIS")
    print("-" * 40)

    rank = guess_rank(pw)
    print(f"📊 Guess rank estimate: {rank:,}")
    print("🧠 Classification:", classify(rank))

    print("\n📌 Signals detected:")
    is_mangle, base = matches_mangling(pw)
    if is_mangle:
        print(f"• Mangled dictionary word detected: base='{base}'")
    if is_word_year_symbol(pw):
        print("• Word+year+symbol pattern detected")
    if has_context(pw):
        print("• Context-based term detected (season/year)")
    if is_personal_info(pw):
        print("• Possible personal-info-based password")
    if has_keyboard(pw):
        print("• Keyboard pattern detected")
    if has_sequence(pw):
        print("• Sequential pattern detected")
    if has_repetition(pw):
        print("• Character repetition detected")
    if len(re.split(r"[^\w]+", pw)) >= 4:
        print("• Passphrase structure detected (good sign)")

# -------------------------------------------------
if __name__ == "__main__":
    pw = input("Enter password: ")
    evaluate_password(pw)