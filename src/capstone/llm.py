"""Planner and judges. MockLLM is extractive and offline; OpenAILLM uses any OpenAI-compatible API
(Nebius Token Factory by default)."""

import json
import os
import re
from typing import Protocol

STOP = {
    "a",
    "an",
    "the",
    "of",
    "and",
    "or",
    "to",
    "in",
    "on",
    "for",
    "with",
    "by",
    "from",
    "is",
    "are",
    "was",
    "were",
    "be",
    "been",
    "this",
    "that",
    "these",
    "those",
    "we",
    "our",
    "it",
    "its",
    "as",
    "at",
    "which",
    "can",
    "than",
    "into",
    "via",
    "using",
    "use",
    "used",
    "show",
    "shows",
    "new",
    "also",
    "not",
}

PLAN_PROMPT = """You turn a research paper abstract into an explainer.
Return JSON with keys:
  claims: 3-5 short factual claims, each taken directly from the abstract
  narration: about 110 words, plain English, built ONLY from those claims, no new numbers or facts
  image_prompt: a visual metaphor for the core method; no text, letters, charts or logos
  motion_prompt: one sentence describing gentle camera or object motion for a 5 second clip
Title: {title}
Abstract: {abstract}
{feedback}"""

JUDGE_PROMPT = """Check the narration against the abstract. A sentence is supported only if the
abstract states it or it is a plain restatement. Return JSON:
  {{"verdict": "faithful" | "unfaithful", "unsupported": [sentences that are not supported]}}
Abstract: {abstract}
Narration: {narration}"""


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 2}


class LLM(Protocol):
    def plan(self, record: dict, feedback: str = "") -> dict: ...
    def judge_narration(self, abstract: str, narration: str) -> dict: ...


def lexical_judge(abstract: str, narration: str, threshold: float = 0.6) -> dict:
    """Baseline judge: a sentence is supported if most of its content words occur in the abstract."""
    vocab = _words(abstract)
    unsupported = []
    for s in _sentences(narration):
        w = _words(s)
        if w and len(w & vocab) / len(w) < threshold:
            unsupported.append(s)
    return {"verdict": "unfaithful" if unsupported else "faithful", "unsupported": unsupported}


class MockLLM:
    """Offline planner: picks the abstract's first sentences as claims and narrates them."""

    def plan(self, record: dict, feedback: str = "") -> dict:
        sents = _sentences(record["abstract"])
        claims = sents[:4]
        narration = f"This paper is titled {record['title']}. " + " ".join(claims)
        words = narration.split()
        narration = " ".join(words[:130])
        if not narration.endswith("."):
            narration += "."
        topic = ", ".join(sorted(_words(record["title"]))[:5])
        return {
            "claims": claims,
            "narration": narration,
            "image_prompt": f"Editorial illustration, visual metaphor for {topic}, no text",
            "motion_prompt": "Slow camera push-in with soft parallax on the main object",
        }

    def judge_narration(self, abstract: str, narration: str) -> dict:
        # The title sentence is allowed; judge the rest.
        body = re.sub(r"^This paper is titled .*?\.\s", "", narration)
        return lexical_judge(abstract, body)


class OpenAILLM:
    """Planner + judge over an OpenAI-compatible endpoint, with JSON output."""

    def __init__(self, model: str | None = None, base_url: str | None = None):
        from openai import OpenAI

        self.client = OpenAI(
            base_url=base_url or os.environ.get("OPENAI_BASE_URL"),
            api_key=os.environ.get("NEBIUS_API_KEY") or os.environ.get("OPENAI_API_KEY"),
        )
        self.model = model or os.environ.get("PLANNER_MODEL", "meta-llama/Llama-3.3-70B-Instruct")
        self.usage = {"prompt_tokens": 0, "completion_tokens": 0}

    def _json(self, prompt: str) -> dict:
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0,
        )
        if resp.usage:
            self.usage["prompt_tokens"] += resp.usage.prompt_tokens
            self.usage["completion_tokens"] += resp.usage.completion_tokens
        return json.loads(resp.choices[0].message.content)

    def plan(self, record: dict, feedback: str = "") -> dict:
        fb = (
            f"Your previous narration had unsupported sentences, remove them: {feedback}"
            if feedback
            else ""
        )
        return self._json(
            PLAN_PROMPT.format(title=record["title"], abstract=record["abstract"], feedback=fb)
        )

    def judge_narration(self, abstract: str, narration: str) -> dict:
        return self._json(JUDGE_PROMPT.format(abstract=abstract, narration=narration))
