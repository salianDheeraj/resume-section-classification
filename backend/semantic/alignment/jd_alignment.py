from __future__ import annotations

import re
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict
from backend.semantic.models.entry import SemanticEntry
from backend.semantic.models.fragment import SemanticFragment

class JDAlignmentResult(BaseModel):
    """
    Structure representing alignment matching of an entry to a job description.
    """
    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    entry_id: UUID
    alignment_score: float = 0.0
    matching_keywords: list[str] = Field(default_factory=list)
    missing_keywords: list[str] = Field(default_factory=list)
    alignment_feedback: str

class JDAlignmentEngine:
    """
    Computes semantic and keyword alignment between reconstructed resume elements
    and job description target text profiles.
    """

    @classmethod
    def align_entry(
        cls, 
        entry: SemanticEntry, 
        fragments: list[SemanticFragment],
        jd_text: str
    ) -> JDAlignmentResult:
        """
        Maps a single SemanticEntry to the JD target profile.
        """
        norm_jd = jd_text.lower()
        
        # 1. Collect entry text from fragments
        frag_by_id = {f.id: f for f in fragments}
        entry_texts = []
        if entry.title:
            entry_texts.append(entry.title)
        for fid in entry.fragment_ids:
            if fid in frag_by_id:
                entry_texts.append(frag_by_id[fid].text)
                
        full_entry_text = " ".join(entry_texts).lower()

        # 2. Keyword alignment scanning
        # Pull key professional words from the JD text
        jd_keywords = set(re.findall(r"\b[a-zA-Z]{3,15}\b", norm_jd))
        
        # Simple stop words filter
        stop_words = {"with", "that", "this", "from", "your", "will", "have", "more", "work", "team", "data"}
        jd_keywords = {w for w in jd_keywords if w not in stop_words and len(w) > 3}

        # 3. Match against entry
        matching = []
        for kw in sorted(jd_keywords):
            if kw in full_entry_text:
                matching.append(kw)

        # Truncate lists for concise rendering
        matching = matching[:6]
        
        # Determine missing keywords (take a subset of unmatched JD words)
        unmatched = [kw for kw in sorted(jd_keywords) if kw not in full_entry_text]
        missing = unmatched[:5]

        # Calculate alignment score
        score = 0.0
        if jd_keywords:
            score = len(matching) / max(1, (len(matching) + len(missing)))
            
        feedback = f"Reconstructed entry matches {len(matching)} JD keywords: {', '.join(matching)}."
        if missing:
            feedback += f" Consider integrating keywords: {', '.join(missing)} to boost alignment."

        return JDAlignmentResult(
            entry_id=entry.id,
            alignment_score=round(score, 2),
            matching_keywords=matching,
            missing_keywords=missing,
            alignment_feedback=feedback
        )
