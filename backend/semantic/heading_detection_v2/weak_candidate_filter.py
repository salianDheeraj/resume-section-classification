from __future__ import annotations

import re
from dataclasses import dataclass

from backend.semantic.heading_detection_v2.feature_extractor import BlockFeatures


@dataclass(frozen=True, slots=True)
class WeakCandidate:
    features: BlockFeatures
    excluded_reason: str | None = None

    @property
    def block_id(self) -> str:
        return self.features.block_id

    @property
    def text(self) -> str:
        return self.features.text


class PermissiveFilter:
    """Exclude only blocks containing obvious contact-information patterns."""

    EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
    PHONE_PATTERN = re.compile(r"(?:\+?1[-.\s]?)?\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}")
    URL_PATTERN = re.compile(r"https?://[^\s]+|www\.[^\s]+", re.IGNORECASE)

    @classmethod
    def filter(cls, features: BlockFeatures) -> WeakCandidate:
        text = features.text.strip()
        for reason, pattern in (
            ("email", cls.EMAIL_PATTERN),
            ("phone", cls.PHONE_PATTERN),
            ("url", cls.URL_PATTERN),
        ):
            if pattern.search(text):
                return WeakCandidate(features=features, excluded_reason=reason)
        return WeakCandidate(features=features)

    @classmethod
    def filter_batch(cls, features_list: list[BlockFeatures]) -> list[WeakCandidate]:
        return [cls.filter(features) for features in features_list]
