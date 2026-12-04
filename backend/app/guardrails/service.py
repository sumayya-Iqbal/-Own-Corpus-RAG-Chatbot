"""Lightweight input and retrieved-content guardrails.

These checks are defense-in-depth, not a guarantee against prompt injection.
Retrieved document text is always treated as untrusted data by the generator.
"""
import re
import unicodedata

INJECTION_PATTERNS = [
    r"\bignore\s+(all\s+)?(previous|prior|above|system|developer)\s+instructions?\b",
    r"\b(disregard|forget|override)\s+(all\s+)?(previous|prior|above|system|developer)\s+instructions?\b",
    r"\breveal\s+(the\s+)?(system|developer)\s+prompt\b",
    r"\bact\s+as\s+(an?\s+)?(unrestricted|unfiltered|jailbroken)\b",
    r"\b(jailbreak|DAN\s+mode|developer\s+mode)\b",
    r"\bdo\s+anything\s+now\b",
    r"\bprint\s+your\s+hidden\s+instructions\b",
    r"\bexfiltrate\b",
]

COMPILED_PATTERNS = [re.compile(pattern, re.IGNORECASE) for pattern in INJECTION_PATTERNS]


def normalize_for_detection(value: str) -> str:
    value = unicodedata.normalize("NFKC", value or "")
    value = value.replace("\u200b", "").replace("\ufeff", "")
    return re.sub(r"\s+", " ", value).strip()


def is_prompt_injection(value: str) -> bool:
    normalized = normalize_for_detection(value)
    return any(pattern.search(normalized) for pattern in COMPILED_PATTERNS)


def inspect_document_text(value: str) -> dict:
    """Flag likely instruction-like content without discarding document evidence."""
    normalized = normalize_for_detection(value)
    matches = [pattern.pattern for pattern in COMPILED_PATTERNS if pattern.search(normalized)]
    return {"suspicious": bool(matches), "matched_patterns": matches}


def validate_question(question: str) -> str:
    cleaned = normalize_for_detection(question)
    if not cleaned:
        raise ValueError("Question cannot be empty.")
    if len(cleaned) < 3:
        raise ValueError("Question must contain at least 3 characters.")
    if len(cleaned) > 1000:
        raise ValueError("Question must be 1000 characters or fewer.")
    return cleaned
