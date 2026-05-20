from __future__ import annotations

import re

class HeadingNormalizer:
    def normalize(self, text: str) -> str:
        """Standard heading normalization.
        
        Lowercases, collapses whitespace, strips leading/trailing punctuation and symbols.
        """
        if not text:
            return ""
        # Lowercase
        t = text.lower()
        # Strip trailing colons, periods, dashes, or spaces
        t = re.sub(r"^[\s•\-*▪+]*", "", t)  # strip leading bullets/spaces
        t = re.sub(r"[\s:.\-–—*▪+]*$", "", t)  # strip trailing colons, dashes, etc.
        # Collapse multiple whitespaces
        t = " ".join(t.split())
        return t

    def normalize_aggressive(self, text: str) -> str:
        """Aggressive normalization for fuzzy comparison.
        
        Strips numbers, special characters, and isolates core alphabetic tokens.
        """
        t = self.normalize(text)
        # Strip all digits
        t = re.sub(r"\d+", "", t)
        # Strip non-alphanumeric chars entirely
        t = re.sub(r"[^a-zA-Z\s]", "", t)
        # Collapse whitespace again
        t = " ".join(t.split())
        return t

    def extract_core_tokens(self, text: str) -> list[str]:
        """Tokenizes text, returning alphanumeric tokens in lowercase."""
        normalized = self.normalize_aggressive(text)
        return [tok for tok in normalized.split() if tok]
