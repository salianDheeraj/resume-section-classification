from __future__ import annotations

import re
from dataclasses import dataclass
from backend.models import SectionType

@dataclass(slots=True)
class LexiconMatch:
    canonical_label: str
    section_type: SectionType
    match_type: str  # "exact" | "fuzzy" | "prefix" | "contains" | "none"
    edit_distance: int
    confidence: float

# Substantially expanded heading aliases mapping to standard canonical titles and types
CANONICAL_HEADINGS: dict[str, tuple[str, SectionType]] = {
    # Summary & Objective
    "summary": ("Summary", SectionType.CAREER_OBJECTIVE),
    "professional summary": ("Summary", SectionType.CAREER_OBJECTIVE),
    "career summary": ("Summary", SectionType.CAREER_OBJECTIVE),
    "executive summary": ("Summary", SectionType.CAREER_OBJECTIVE),
    "profile": ("Profile", SectionType.PERSONAL_DETAILS),
    "professional profile": ("Profile", SectionType.PERSONAL_DETAILS),
    "personal profile": ("Profile", SectionType.PERSONAL_DETAILS),
    "objective": ("Objective", SectionType.CAREER_OBJECTIVE),
    "career objective": ("Career Objective", SectionType.CAREER_OBJECTIVE),

    "about me": ("About Me", SectionType.PERSONAL_DETAILS),
    "about": ("About Me", SectionType.PERSONAL_DETAILS),
    
    # Experience / Work History
    "experience": ("Experience", SectionType.EXPERIENCE),
    "work experience": ("Experience", SectionType.EXPERIENCE),
    "professional experience": ("Experience", SectionType.EXPERIENCE),
    "employment history": ("Experience", SectionType.EXPERIENCE),
    "employment": ("Experience", SectionType.EXPERIENCE),
    "work history": ("Experience", SectionType.EXPERIENCE),
    "career history": ("Experience", SectionType.EXPERIENCE),
    "professional history": ("Experience", SectionType.EXPERIENCE),
    "occupational history": ("Experience", SectionType.EXPERIENCE),
    "relevant experience": ("Experience", SectionType.EXPERIENCE),
    
    # Education
    "education": ("Education", SectionType.EDUCATION_QUALIFICATION),
    "academic background": ("Education", SectionType.EDUCATION_QUALIFICATION),
    "academic history": ("Education", SectionType.EDUCATION_QUALIFICATION),
    "academic profile": ("Education", SectionType.EDUCATION_QUALIFICATION),
    "qualification": ("Education", SectionType.EDUCATION_QUALIFICATION),
    "qualifications": ("Education", SectionType.EDUCATION_QUALIFICATION),
    "academic qualifications": ("Education", SectionType.EDUCATION_QUALIFICATION),
    "education qualification": ("Education Qualification", SectionType.EDUCATION_QUALIFICATION),
    "education qualifications": ("Education Qualification", SectionType.EDUCATION_QUALIFICATION),
    "coursework": ("Coursework", SectionType.EDUCATION_QUALIFICATION),
    "relevant coursework": ("Coursework", SectionType.EDUCATION_QUALIFICATION),
    
    # Skills
    "skills": ("Skills", SectionType.TECHNICAL_SKILLS),
    "technical skills": ("Skills", SectionType.TECHNICAL_SKILLS),
    "core competencies": ("Skills", SectionType.TECHNICAL_SKILLS),
    "core competency": ("Skills", SectionType.TECHNICAL_SKILLS),
    "key skills": ("Skills", SectionType.TECHNICAL_SKILLS),
    "technical expertise": ("Skills", SectionType.TECHNICAL_SKILLS),
    "skills expertise": ("Skills", SectionType.TECHNICAL_SKILLS),
    "areas of expertise": ("Skills", SectionType.TECHNICAL_SKILLS),
    "professional skills": ("Skills", SectionType.TECHNICAL_SKILLS),
    "languages and technologies": ("Skills", SectionType.TECHNICAL_SKILLS),
    
    # Projects
    "projects": ("Projects", SectionType.PROJECT),
    "selected projects": ("Projects", SectionType.PROJECT),
    "key projects": ("Projects", SectionType.PROJECT),
    "academic projects": ("Projects", SectionType.PROJECT),
    "personal projects": ("Projects", SectionType.PROJECT),
    "technical projects": ("Projects", SectionType.PROJECT),
    "university projects": ("Projects", SectionType.PROJECT),
    
    # Certifications & Training
    "certifications": ("Certifications", SectionType.ACHIEVEMENT),
    "certificates": ("Certifications", SectionType.ACHIEVEMENT),
    "professional certifications": ("Certifications", SectionType.ACHIEVEMENT),
    "training": ("Training", SectionType.ACHIEVEMENT),
    "trainings": ("Training", SectionType.ACHIEVEMENT),
    "training certifications": ("Certifications", SectionType.ACHIEVEMENT),
    "courses": ("Courses", SectionType.ACHIEVEMENT),
    
    # Awards & Achievements
    "awards": ("Awards", SectionType.ACHIEVEMENT),
    "honors": ("Awards", SectionType.ACHIEVEMENT),
    "honors awards": ("Awards", SectionType.ACHIEVEMENT),
    "achievements": ("Achievements", SectionType.ACHIEVEMENT),
    "key achievements": ("Achievements", SectionType.ACHIEVEMENT),
    
    # Publications & Research
    "publications": ("Publications", SectionType.ACHIEVEMENT),
    "selected publications": ("Publications", SectionType.ACHIEVEMENT),
    "research": ("Research", SectionType.ACHIEVEMENT),
    "research experience": ("Research", SectionType.ACHIEVEMENT),
    "thesis": ("Research", SectionType.ACHIEVEMENT),
    
    # Volunteer Work
    "volunteer": ("Volunteer", SectionType.CO_CURRICULAR),
    "volunteer experience": ("Volunteer", SectionType.CO_CURRICULAR),
    "volunteer work": ("Volunteer", SectionType.CO_CURRICULAR),
    "voluntary work": ("Volunteer", SectionType.CO_CURRICULAR),
    
    # Internships
    "internship": ("Internship", SectionType.INTERNSHIP),
    "internships": ("Internship", SectionType.INTERNSHIP),
    "internship experience": ("Internship", SectionType.INTERNSHIP),
    
    # Co-curricular & Extracurricular
    "co curricular": ("Co-Curricular", SectionType.CO_CURRICULAR),
    "cocurricular": ("Co-Curricular", SectionType.CO_CURRICULAR),
    "extracurricular": ("Co-Curricular", SectionType.CO_CURRICULAR),
    "extracurricular activities": ("Co-Curricular", SectionType.CO_CURRICULAR),
    "extracurriculars": ("Co-Curricular", SectionType.CO_CURRICULAR),
    "activities": ("Co-Curricular", SectionType.CO_CURRICULAR),
    "leadership": ("Leadership", SectionType.CO_CURRICULAR),
    "interests": ("Interests", SectionType.CO_CURRICULAR),
    "hobbies": ("Interests", SectionType.CO_CURRICULAR),
    "personal interests": ("Interests", SectionType.CO_CURRICULAR),
    
    # Languages
    "languages": ("Languages", SectionType.CO_CURRICULAR),
    "languages spoken": ("Languages", SectionType.CO_CURRICULAR),
    
    # Personal Details / Contact
    "personal details": ("Personal Details", SectionType.PERSONAL_DETAILS),
    "contact": ("Personal Details", SectionType.PERSONAL_DETAILS),
    "contact details": ("Personal Details", SectionType.PERSONAL_DETAILS),
    "contact info": ("Personal Details", SectionType.PERSONAL_DETAILS),
    "contact information": ("Personal Details", SectionType.PERSONAL_DETAILS),
    "portfolio": ("Portfolio", SectionType.PERSONAL_DETAILS),
    "links": ("Links", SectionType.PERSONAL_DETAILS),
    
    # Images / Photos
    "image": ("Image", SectionType.IMAGE),
    "photo": ("Image", SectionType.IMAGE),
    
    # Additional info
    "additional information": ("Additional Information", SectionType.UNKNOWN),
    "references": ("References", SectionType.UNKNOWN),
    "referees": ("References", SectionType.UNKNOWN),
}

def edit_distance(s1: str, s2: str) -> int:
    """Calculates Levenshtein edit distance between s1 and s2."""
    if len(s1) < len(s2):
        return edit_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)

    previous_row = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (0 if c1 == c2 else 1)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row

    return previous_row[-1]

class HeadingLexicon:
    def lookup(self, normalized_text: str) -> LexiconMatch | None:
        """Looks up exact canonical heading match."""
        match = CANONICAL_HEADINGS.get(normalized_text)
        if match:
            return LexiconMatch(
                canonical_label=match[0],
                section_type=match[1],
                match_type="exact",
                edit_distance=0,
                confidence=0.95
            )
        return None

    def fuzzy_lookup(self, normalized_text: str, max_distance: int = 2) -> list[LexiconMatch]:
        """Performs fuzzy matching using edit distance or prefix checks."""
        matches: list[LexiconMatch] = []
        if not normalized_text:
            return matches

        # Exact check first
        exact = self.lookup(normalized_text)
        if exact:
            return [exact]

        # Token-based prefix/contains checks
        tokens = normalized_text.split()
        for alias, (canonical_label, section_type) in CANONICAL_HEADINGS.items():
            alias_tokens = alias.split()
            # 1. Edit distance matching for single-word / short headings
            if len(normalized_text) > 3 and abs(len(normalized_text) - len(alias)) <= max_distance:
                dist = edit_distance(normalized_text, alias)
                if dist <= max_distance:
                    # Confidence decays with edit distance
                    conf = round(0.95 - (dist * 0.15), 2)
                    matches.append(
                        LexiconMatch(
                            canonical_label=canonical_label,
                            section_type=section_type,
                            match_type="fuzzy",
                            edit_distance=dist,
                            confidence=conf
                        )
                    )
                    continue

            # 2. Token overlap check (if multi-word and overlaps significantly)
            if len(tokens) > 1 and len(alias_tokens) > 1:
                intersect = set(tokens).intersection(set(alias_tokens))
                union = set(tokens).union(set(alias_tokens))
                jaccard = len(intersect) / len(union) if union else 0.0
                if jaccard >= 0.6:
                    matches.append(
                        LexiconMatch(
                            canonical_label=canonical_label,
                            section_type=section_type,
                            match_type="fuzzy",
                            edit_distance=-1,
                            confidence=round(0.70 + (jaccard * 0.15), 2)
                        )
                    )
                    continue

            # 3. Prefix matching
            if len(normalized_text) > 4:
                is_prefix = False
                if len(alias_tokens) == 1 and alias.startswith(normalized_text):
                    is_prefix = True
                elif len(alias_tokens) > 1 and len(tokens) > 1 and alias.startswith(normalized_text):
                    is_prefix = True
                
                if is_prefix:
                    matches.append(
                        LexiconMatch(
                            canonical_label=canonical_label,
                            section_type=section_type,
                            match_type="prefix",
                            edit_distance=-1,
                            confidence=0.75
                        )
                    )


        # Sort matches by confidence descending
        matches.sort(key=lambda m: m.confidence, reverse=True)
        return matches

    def prefix_lookup(self, normalized_text: str) -> LexiconMatch | None:
        """Finds closest prefix match if any."""
        matches = self.fuzzy_lookup(normalized_text)
        prefix_matches = [m for m in matches if m.match_type in ("prefix", "exact")]
        return prefix_matches[0] if prefix_matches else None
