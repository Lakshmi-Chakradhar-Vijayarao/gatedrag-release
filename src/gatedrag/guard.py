"""Standalone runtime guardrail for existing RAG pipelines.

Layers claim-level verification on top of any RAG system without replacing it.
No server, no ingestion, no configuration required.

    from gatedrag import verify

    result = verify(
        answer="The rate limit is 100 requests per minute.",
        passages=["Rate limits: 100 req/min for free tier", "Premium: 1000 req/min"],
    )
    if result.decision == "ABSTAIN":
        return fallback_response
    return result.answer   # same as the answer you passed in
"""

from __future__ import annotations

from dataclasses import dataclass

from gatedrag.data.corpus import Chunk
from gatedrag.models.retrieval import Hit
from gatedrag.models.verify import verify as _verify_internal


@dataclass(frozen=True)
class GuardResult:
    decision: str                    # "ACCEPT" or "ABSTAIN"
    support: float                   # mean claim support in [0, 1]
    unsupported_claims: tuple[str, ...]
    reason: str


def verify(
    answer: str,
    passages: list[str],
    *,
    min_support: float = 0.5,
    min_claim_support: float = 0.6,
) -> GuardResult:
    """Verify that the answer's claims are supported by the retrieved passages.

    Drops in after your existing retriever and generator — pass whatever text
    your pipeline produced and the passages it retrieved.

    Args:
        answer:            The LLM's answer text.
        passages:          Passage texts your retriever returned (plain strings).
        min_support:       Mean claim support threshold for ACCEPT (default 0.5).
        min_claim_support: Per-claim support threshold below which a claim is
                           flagged as unsupported (default 0.6).

    Returns:
        GuardResult with decision ("ACCEPT" or "ABSTAIN"), support score [0, 1],
        list of unsupported claim strings, and a human-readable reason.

    Examples:
        >>> from gatedrag import verify
        >>> r = verify("Paris is the capital of France.", ["Paris is France's capital city."])
        >>> r.decision
        'ACCEPT'
        >>> r = verify("The sky is green.", ["The sky appears blue due to Rayleigh scattering."])
        >>> r.decision
        'ABSTAIN'
    """
    if not passages:
        return GuardResult("ABSTAIN", 0.0, (), "no passages supplied")

    hits = [
        Hit(
            chunk=Chunk(chunk_id=str(i), doc_id="doc", title="", text=p),
            score=1.0,
            rank=i,
        )
        for i, p in enumerate(passages)
    ]

    v = _verify_internal(answer, hits, min_claim_support=min_claim_support)

    if v.abstained:
        return GuardResult("ABSTAIN", v.support, v.unsupported_claims, "answer abstained")

    if v.n_claims == 0:
        return GuardResult("ABSTAIN", 0.0, (), "no verifiable claims found in answer")

    if v.support >= min_support:
        return GuardResult(
            "ACCEPT",
            v.support,
            v.unsupported_claims,
            f"{v.n_claims} claim(s) checked; mean support {v.support:.2f}",
        )

    n_bad = len(v.unsupported_claims)
    return GuardResult(
        "ABSTAIN",
        v.support,
        v.unsupported_claims,
        f"{n_bad} of {v.n_claims} claim(s) unsupported "
        f"(mean support {v.support:.2f} < threshold {min_support})",
    )
