"""gatedrag: a RAG service with a runtime guardrail and a release gate whose own error rates are measured."""

__version__ = "0.2.0"

from gatedrag.guard import GuardResult, verify

__all__ = ["verify", "GuardResult"]
