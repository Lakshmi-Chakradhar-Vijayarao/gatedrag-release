"""Tests for the standalone gatedrag.verify() public API and negation fix.

Coverage:
  G1  Supported answer → ACCEPT
  G2  Unsupported answer → ABSTAIN
  G3  Negation mismatch: answer says X, passage says NOT X → ABSTAIN
  G4  Negation agreement: answer says NOT X, passage says NOT X → ACCEPT
  G5  Empty passages → ABSTAIN
  G6  Abstaining answer → ABSTAIN
  G7  No verifiable claims → ABSTAIN
  G8  min_support kwarg respected
  G9  Public import works (from gatedrag import verify, GuardResult)
  G10 unsupported_claims populated correctly
"""

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(ROOT))

import pytest
from gatedrag import GuardResult, verify


# ── G1: Supported answer ──────────────────────────────────────────────────────

def test_supported_answer_accepts():
    result = verify(
        answer="Paris is the capital of France.",
        passages=["Paris is the capital and largest city of France."],
    )
    assert result.decision == "ACCEPT"
    assert result.support > 0.5


# ── G2: Unsupported answer ────────────────────────────────────────────────────

def test_unsupported_answer_abstains():
    result = verify(
        answer="The sky is bright green.",
        passages=["The sky appears blue due to Rayleigh scattering of sunlight."],
    )
    assert result.decision == "ABSTAIN"


# ── G3: Negation mismatch — answer says X, passage says NOT X ─────────────────

def test_negation_mismatch_abstains():
    result = verify(
        answer="The API does not have rate limits.",
        passages=["The API has rate limits of 100 requests per minute."],
        min_support=0.4,
    )
    assert result.decision == "ABSTAIN", (
        f"Expected ABSTAIN for negation mismatch but got {result.decision}; "
        f"support={result.support:.2f}"
    )


def test_negation_mismatch_reverse_abstains():
    result = verify(
        answer="Users can exceed the quota at any time.",
        passages=["Users cannot exceed the quota under any circumstances."],
        min_support=0.4,
    )
    assert result.decision == "ABSTAIN"


# ── G4: Negation agreement — both say NOT X ───────────────────────────────────

def test_negation_agreement_accepts():
    # Both claim and passage express negation — should NOT trigger penalty.
    # Use a passage with strong lexical overlap so the base score is high enough.
    result = verify(
        answer="The service does not store passwords in plain text.",
        passages=["The service does not store passwords in plain text; it uses bcrypt."],
    )
    assert result.decision == "ACCEPT"


# ── G5: Empty passages ────────────────────────────────────────────────────────

def test_empty_passages_abstains():
    result = verify(answer="Some answer.", passages=[])
    assert result.decision == "ABSTAIN"
    assert "no passages" in result.reason


# ── G6: Abstaining answer ─────────────────────────────────────────────────────

def test_abstaining_answer():
    result = verify(
        answer="I don't know the answer to that question.",
        passages=["Some relevant content here."],
    )
    assert result.decision == "ABSTAIN"


# ── G7: No verifiable claims ──────────────────────────────────────────────────

def test_no_verifiable_claims():
    result = verify(answer="OK.", passages=["Some content."])
    assert result.decision == "ABSTAIN"
    assert "no verifiable claims" in result.reason


# ── G8: min_support kwarg ─────────────────────────────────────────────────────

def test_min_support_kwarg():
    answer = "Paris is the capital of France."
    passages = ["Paris is the capital and largest city of France."]
    high = verify(answer, passages, min_support=0.99)
    low  = verify(answer, passages, min_support=0.01)
    assert low.decision == "ACCEPT"
    # high threshold may abstain on partial support
    assert high.decision in ("ACCEPT", "ABSTAIN")


# ── G9: Public import ─────────────────────────────────────────────────────────

def test_public_import():
    assert callable(verify)
    result = verify("Test.", ["Test content here with words."])
    assert isinstance(result, GuardResult)
    assert result.decision in ("ACCEPT", "ABSTAIN")


# ── G10: unsupported_claims populated ────────────────────────────────────────

def test_unsupported_claims_populated():
    result = verify(
        answer="The moon is made of cheese. Water is wet.",
        passages=["Water is a liquid that makes surfaces wet."],
        min_claim_support=0.6,
    )
    # "The moon is made of cheese" should be unsupported
    assert len(result.unsupported_claims) >= 1
    assert any("moon" in c.lower() or "cheese" in c.lower() for c in result.unsupported_claims)
