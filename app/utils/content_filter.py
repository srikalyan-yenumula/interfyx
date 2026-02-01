"""Content filter for flagging suspicious content."""
from typing import List, Tuple
import re

# Keywords that trigger auto-flagging for admin review
FLAGGED_KEYWORDS = [
    # Confidentiality concerns
    "exact question",
    "confidential",
    "nda",
    "non-disclosure",
    "don't share",
    "do not share",
    "secret",
    "leaked",
    "private information",
    
    # Specific question patterns
    "the question was",
    "they asked exactly",
    "word for word",
    "copy of the paper",
    
    # Proprietary content
    "internal document",
    "company secret",
    "proprietary",
]

# Patterns for detecting interview questions (not just discussion)
QUESTION_PATTERNS = [
    r"Q\d+[\.:]\s*.{20,}",  # Q1: question...
    r"Question\s*\d+[\.:]\s*.{20,}",
    r"Problem\s*\d+[\.:]\s*.{20,}",
]


def check_content_safety(content: str) -> Tuple[bool, List[str]]:
    """
    Check content for safety violations.
    
    Returns:
        Tuple of (is_flagged, list_of_matched_reasons)
    """
    content_lower = content.lower()
    matched_reasons = []
    
    # Check for flagged keywords
    for keyword in FLAGGED_KEYWORDS:
        if keyword.lower() in content_lower:
            matched_reasons.append(f"Contains keyword: '{keyword}'")
    
    # Check for question patterns
    for pattern in QUESTION_PATTERNS:
        if re.search(pattern, content, re.IGNORECASE):
            matched_reasons.append("Contains structured question format")
            break
    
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

### ❌ DO NOT share:
- Exact interview questions word-for-word
- Confidential company information
- Proprietary test papers or assignments
- Any content marked as NDA/confidential

### ⚠️ Content that violates these guidelines will be flagged for review and may be removed.
"""
