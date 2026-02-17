"""Content filter for flagging nonsense/gibberish content."""
from typing import List, Tuple
import re

# Common keyboard mashing patterns
KEYBOARD_MASH_PATTERNS = [
    r"asdf",
    r"qwer",
    r"zxcv",
    r"hjkl",
    r"uiop",
    r"jkl;",
    r"fgh",
    r"bnm",
    r"aaa{3,}",  # 3+ repeated 'a'
    r"(.)\1{4,}",  # Any character repeated 5+ times
]

# Sensitive interview-disclosure patterns that should be auto-flagged
SENSITIVE_DISCLOSURE_PATTERNS = [
    r"\bconfidential\b",
    r"\bnda\b",
    r"\bnon[\s\-]*disclosure\b",
    r"\bdo[\s\-]*not[\s\-]*share\b",
    r"\bdon['’]?t[\s\-]*share\b",
    # Capture variants like "exact interview questions", "actual coding questions", etc.
    r"\b(?:exact|actual|real|verbatim|leaked?)\b(?:\s+\w+){0,4}\s+\bquestion(?:s)?\b",
]

# Minimum content length to apply nonsense detection (short content is allowed)
MIN_LENGTH_FOR_CHECK = 20


def check_content_safety(content: str) -> Tuple[bool, List[str]]:
    """
    Check content for nonsense/gibberish text.
    
    Returns:
        Tuple of (is_flagged, list_of_matched_reasons)
    """
    matched_reasons = []
    
    content_lower = content.lower()
    normalized_content = re.sub(r"[^a-z0-9]+", " ", content_lower).strip()

    # 0. Check for sensitive/confidential interview-disclosure terms first.
    # This applies even to short text snippets.
    for pattern in SENSITIVE_DISCLOSURE_PATTERNS:
        if re.search(pattern, content_lower) or re.search(pattern, normalized_content):
            matched_reasons.append("Contains sensitive/confidential interview disclosure terms")
            break

    # Skip nonsense-only checks for very short content
    if len(content.strip()) < MIN_LENGTH_FOR_CHECK:
        return len(matched_reasons) > 0, matched_reasons
    
    # 1. Check for keyboard mashing patterns
    for pattern in KEYBOARD_MASH_PATTERNS:
        if re.search(pattern, content_lower):
            matched_reasons.append("Contains keyboard mashing pattern")
            break
    
    # 2. Check for excessive repeated characters (like "aaaabbbbcccc")
    # Count sequences of 3+ repeated characters
    repeated_char_matches = re.findall(r'(.)\1{2,}', content_lower)
    if len(repeated_char_matches) >= 3:
        matched_reasons.append("Excessive repeated characters")
    
    # 3. Check vowel ratio (gibberish tends to have very low vowel ratio)
    # Only check alphabetic characters
    alpha_chars = re.sub(r'[^a-z]', '', content_lower)
    if len(alpha_chars) >= 15:
        vowels = len(re.findall(r'[aeiou]', alpha_chars))
        vowel_ratio = vowels / len(alpha_chars) if len(alpha_chars) > 0 else 0
        # Normal English has ~38% vowels, flag if below 10%
        if vowel_ratio < 0.10:
            matched_reasons.append("Abnormally low vowel ratio (likely gibberish)")
    
    # 4. Check for random character sequences (no real words)
    # Split into words and check average word length
    words = re.findall(r'[a-z]+', content_lower)
    if len(words) >= 5:
        # Check if most words are very short or unusually long
        avg_word_length = sum(len(w) for w in words) / len(words)
        if avg_word_length < 2:
            matched_reasons.append("Suspiciously short average word length")
        elif avg_word_length > 15:
            matched_reasons.append("Suspiciously long average word length (no spaces?)")
    
    # 5. Check for excessive special characters / numbers mixed with letters
    special_ratio = len(re.findall(r'[^a-z\s.,!?\-\']', content_lower)) / len(content) if len(content) > 0 else 0
    if special_ratio > 0.4:
        matched_reasons.append("Excessive special characters or numbers")
    
    is_flagged = len(matched_reasons) > 0
    return is_flagged, matched_reasons


def sanitize_content(content: str) -> str:
    """
    Basic sanitization of user content.
    Removes potential XSS vectors while preserving formatting.
    """
    # Remove script tags
    content = re.sub(r'<script[^>]*>.*?</script>', '', content, flags=re.DOTALL | re.IGNORECASE)
    
    # Remove event handlers
    content = re.sub(r'\s*on\w+\s*=\s*["\'][^"\']*["\']', '', content, flags=re.IGNORECASE)
    
    # Convert HTML entities
    content = content.replace('<', '&lt;').replace('>', '&gt;')
    
    return content.strip()


# Posting guidelines displayed to users
POSTING_GUIDELINES = """
## Posting Guidelines

### ✅ DO share:
- General interview structure and format
- Types of questions asked (aptitude, DSA, system design)
- Topics to prepare and resources used
- Interview atmosphere and tips
- Your preparation journey

### ❌ DO NOT post:
- Nonsense or gibberish text
- Random keyboard mashing
- Spam content

### ⚠️ Content that violates these guidelines will be flagged for review and may be removed.
"""
