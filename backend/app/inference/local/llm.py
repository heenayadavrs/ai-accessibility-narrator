from __future__ import annotations


class LocalLLM:
    """Lightweight local LLM stub used for query rewrite and short answers without outbound calls."""

    def __init__(self, model_id: str):
        self.model_id = model_id

    def complete(self, prompt: str, *, context: str | None = None, max_tokens: int = 256) -> str:
        # Prefer extractive answer from context; never invent beyond provided text.
        if context:
            lines = [ln.strip() for ln in context.splitlines() if ln.strip()]
            for ln in lines:
                if any(tok.lower() in ln.lower() for tok in prompt.split() if len(tok) > 3):
                    return ln[:max_tokens]
            if lines:
                return f"Based on the document: {lines[0][:max_tokens]}"
        return "I can't determine that from the available evidence."

    def rewrite_query(self, question: str, conversation: list[dict[str, str]]) -> str:
        if not conversation:
            return question.strip()
        last = conversation[-1]
        prior_q = last.get("question") or last.get("user") or ""
        # Resolve simple pronouns using previous question nouns.
        q = question.strip()
        lower = q.lower()
        if lower.startswith(("it ", "that ", "this ", "they ", "he ", "she ")):
            return f"{prior_q} — follow-up: {q}"
        return q
