"""
Pattern matcher for detecting notable log lines with regular expressions.
"""

import re
from typing import Dict, Optional, Tuple

from .config import PATTERNS


class PatternMatcher:
    """Match log lines against configured severity patterns."""

    def __init__(self):
        self.compiled_patterns = {
            level: [
                {
                    "label": self._pattern_label(pattern),
                    "regex": re.compile(pattern),
                }
                for pattern in patterns
            ]
            for level, patterns in PATTERNS.items()
        }

    @staticmethod
    def _pattern_label(pattern: str) -> str:
        """Return a readable pattern label for alert/debug messages."""
        label = pattern.replace("(?i)", "")
        label = label.replace(r"\b", "")
        label = label.replace(".*", " ... ")
        return label[:50]

    def match_line(self, line: str) -> Optional[Tuple[str, str]]:
        """
        Check whether a log line matches any configured pattern.

        Returns:
            A tuple of (level, matched_pattern_label), or None.
        """
        for level, patterns in self.compiled_patterns.items():
            for pattern in patterns:
                if pattern["regex"].search(line):
                    return level, pattern["label"]

        return None

    def extract_error_context(self, line: str) -> Dict:
        """Extract useful details from a log line."""
        context = {
            "has_ip": False,
            "ip_address": None,
            "has_port": False,
            "port": None,
            "has_temperature": False,
            "temperature": None,
        }

        ip_match = re.search(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", line)
        if ip_match:
            context["has_ip"] = True
            context["ip_address"] = ip_match.group()

        # Treat port as a network endpoint value, not the minute/second parts of a timestamp.
        port_match = re.search(r"(?:port\s+|:)(\d{2,5})\b", line, re.IGNORECASE)
        if port_match:
            candidate = int(port_match.group(1))
            if candidate > 1024:
                context["has_port"] = True
                context["port"] = candidate

        temp_match = re.search(r"(\d+)\s*(?:deg|degrees|°)?\s*C\b", line, re.IGNORECASE)
        if temp_match:
            context["has_temperature"] = True
            context["temperature"] = int(temp_match.group(1))

        return context
