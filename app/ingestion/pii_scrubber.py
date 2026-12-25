import re
from typing import Dict, Tuple, List, Optional
from pydantic import BaseModel, Field

try:
    import spacy
    try:
        nlp = spacy.load("en_core_web_sm")
    except Exception:
        nlp = None
except ImportError:
    nlp = None


class ContactCompleteness(BaseModel):
    """
    Summary ledger of contact info presence used for deterministic scoring.
    """
    has_email: bool = Field(default=False, description="Email address detected")
    has_phone: bool = Field(default=False, description="Phone number detected")
    has_linkedin: bool = Field(default=False, description="LinkedIn profile URL detected")
    has_github: bool = Field(default=False, description="GitHub profile URL detected")
    has_location: bool = Field(default=False, description="Physical location or city/state detected")
    has_portfolio: bool = Field(default=False, description="Personal portfolio or domain detected")

    @property
    def completeness_score(self) -> float:
        """Calculate contact completeness score on a 0.0 - 10.0 scale."""
        score = 0.0
        if self.has_email:
            score += 3.0
        if self.has_phone:
            score += 2.5
        if self.has_linkedin:
            score += 2.0
        if self.has_location:
            score += 1.5
        if self.has_github or self.has_portfolio:
            score += 1.0
        return min(10.0, score)


class PIIScrubber:
    """
    Deterministic local PII Scrubber combining compiled regex patterns and spaCy NER.
    Masks phones, emails, physical addresses, and personal links with standardized tokens
    while extracting contact completeness metadata for the audit engine.
    """

    EMAIL_PATTERN = re.compile(
        r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b',
        re.IGNORECASE
    )

    PHONE_PATTERN = re.compile(
        r'(?:\+\d{1,3}[-.\s]?(?:\d{2,5}[-.\s]?){2,4}\d{2,5}\b)|'
        r'(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b'
    )

    _NON_NAME_HEADERS = {
        "SUMMARY", "EXPERIENCE", "WORK EXPERIENCE", "EDUCATION", "SKILLS",
        "PROJECTS", "CERTIFICATIONS", "ACHIEVEMENTS", "CONTACT", "PROFILE",
        "OBJECTIVE", "RESUME", "CURRICULUM VITAE",
    }
    _HEADER_NAME_PATTERN = re.compile(r'^[A-Z][a-z]+(?: [A-Z]\.?)?(?: [A-Z][a-z]+){1,2}$')

    LINKEDIN_PATTERN = re.compile(
        r'(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_-]+/?',
        re.IGNORECASE
    )

    GITHUB_PATTERN = re.compile(
        r'(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_-]+/?',
        re.IGNORECASE
    )

    GENERIC_URL_PATTERN = re.compile(
        r'(?:https?://|www\.)[^\s/$.?#].[^\s]*',
        re.IGNORECASE
    )

    # Street addresses, PO boxes, City/State/ZIP patterns
    ADDRESS_REGEX = re.compile(
        r'\b\d{1,5}\s+[A-Za-z0-9.\s]{2,30}\s+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|Court|Ct|Way|Terrace|Ter|Place|Pl)\b'
        r'|\bP\.?O\.?\s+Box\s+\d+\b'
        r'|\b[A-Za-z\s]+,\s*[A-Z]{2}\s+\d{5}(?:-\d{4})?\b',
        re.IGNORECASE
    )

    @classmethod
    def scrub(cls, text: str) -> Tuple[str, Dict[str, List[str]], ContactCompleteness]:
        """
        Scrubs PII locally from text.
        Returns:
            - redacted_text: Sanitized text with tokens like [EMAIL_REDACTED], [PHONE_REDACTED]
            - audit: Dictionary recording lists of scrubbed items
            - completeness: ContactCompleteness object tracking which channels were present
        """
        audit: Dict[str, List[str]] = {
            "emails": [],
            "phones": [],
            "urls": [],
            "addresses": [],
            "locations": [],
            "names": [],
        }

        # 1. Evaluate Contact Completeness before masking
        has_email = bool(cls.EMAIL_PATTERN.search(text))
        has_phone = bool(cls.PHONE_PATTERN.search(text))
        has_linkedin = bool(cls.LINKEDIN_PATTERN.search(text))
        has_github = bool(cls.GITHUB_PATTERN.search(text))
        has_portfolio = bool(cls.GENERIC_URL_PATTERN.search(text)) and not (has_linkedin or has_github)
        has_location = bool(cls.ADDRESS_REGEX.search(text))

        # 2. Mask Emails
        def email_sub(m: re.Match) -> str:
            audit["emails"].append(m.group(0))
            return "[EMAIL_REDACTED]"
        scrubbed = cls.EMAIL_PATTERN.sub(email_sub, text)

        # 3. Mask Phones
        def phone_sub(m: re.Match) -> str:
            audit["phones"].append(m.group(0))
            return "[PHONE_REDACTED]"
        scrubbed = cls.PHONE_PATTERN.sub(phone_sub, scrubbed)

        # 4. Mask LinkedIn specifically
        def linkedin_sub(m: re.Match) -> str:
            audit["urls"].append(m.group(0))
            return "[URL_REDACTED]"
        scrubbed = cls.LINKEDIN_PATTERN.sub(linkedin_sub, scrubbed)

        # 5. Mask GitHub specifically
        def github_sub(m: re.Match) -> str:
            audit["urls"].append(m.group(0))
            return "[URL_REDACTED]"
        scrubbed = cls.GITHUB_PATTERN.sub(github_sub, scrubbed)

        # 6. Mask other URLs
        def generic_url_sub(m: re.Match) -> str:
            audit["urls"].append(m.group(0))
            return "[URL_REDACTED]"
        scrubbed = cls.GENERIC_URL_PATTERN.sub(generic_url_sub, scrubbed)

        # 7. Mask Physical Street Addresses & PO Boxes
        def address_sub(m: re.Match) -> str:
            audit["addresses"].append(m.group(0))
            return "[ADDRESS_REDACTED]"
        scrubbed = cls.ADDRESS_REGEX.sub(address_sub, scrubbed)

        # 7b. Header candidate name heuristic (partial masking — not guaranteed full anonymization)
        scrub_lines = scrubbed.splitlines()
        for idx, line in enumerate(scrub_lines[:2]):
            cand = line.strip()
            if (
                cand
                and cand.upper() not in cls._NON_NAME_HEADERS
                and cls._HEADER_NAME_PATTERN.match(cand)
            ):
                audit["names"].append(cand)
                scrub_lines[idx] = "[NAME_REDACTED]"
                break
        scrubbed = "\n".join(scrub_lines)

        # 8. spaCy NER Pass for GPE / LOC / PERSON in header/contact zone
        if nlp is not None:
            # We run NER on the first 600 characters where contact location/name resides
            header_window = scrubbed[:600]
            try:
                doc = nlp(header_window)
                for ent in doc.ents:
                    if ent.label_ in ("GPE", "LOC") and len(ent.text) > 2:
                        has_location = True
                        if ent.text not in audit["locations"]:
                            audit["locations"].append(ent.text)
                            header_window = re.sub(rf'\b{re.escape(ent.text)}\b', '[LOCATION_REDACTED]', header_window)
                    elif ent.label_ == "PERSON" and len(ent.text) > 2:
                        if ent.text not in audit["names"]:
                            audit["names"].append(ent.text)
                            header_window = re.sub(rf'\b{re.escape(ent.text)}\b', '[NAME_REDACTED]', header_window)
                scrubbed = header_window + scrubbed[600:]
            except Exception:
                pass

        completeness = ContactCompleteness(
            has_email=has_email,
            has_phone=has_phone,
            has_linkedin=has_linkedin,
            has_github=has_github,
            has_location=has_location,
            has_portfolio=has_portfolio
        )

        return scrubbed, audit, completeness
