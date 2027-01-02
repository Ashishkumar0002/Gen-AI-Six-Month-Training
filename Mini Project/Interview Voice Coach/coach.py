"""Structured coaching using Foundry, or a clearly labelled offline rubric."""
from pathlib import Path
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent
MAX_ANSWER = 8000

class STAR(BaseModel):
    situation: bool
    task: bool
    action: bool
    result: bool

class AnswerFeedback(BaseModel):
    score: int = Field(ge=0, le=10)
    star: STAR
    strengths: list[str]
    improvements: list[str]
    stronger_answer: str
    follow_up_question: str

def validate_answer(answer):
    answer = answer.strip()
    if not answer:
        raise ValueError("Enter an answer before requesting feedback.")
    if len(answer) > MAX_ANSWER:
        raise ValueError("Keep your answer under 8,000 characters.")
    return answer

def offline_feedback(question, answer, stats):
    """Local practice rubric. It does not pretend to understand or grade like an LLM."""
    answer = validate_answer(answer)
    lower = answer.casefold()
    # These are rough wording signals, not a human-like judgement of the answer.
    star = STAR(
        situation=any(x in lower for x in ("project", "during", "when ", "situation")),
        task=any(x in lower for x in ("goal", "task", "needed", "responsib")),
        action=any(x in lower for x in ("i built", "i used", "i created", "i checked", "i made", "i wrote", "i tested")),
        result=any(x in lower for x in ("result", "improved", "completed", "reduced", "achieved", "learned")),
    )
    signals = sum(star.model_dump().values())
    score = min(8, (2 if stats["words"] >= 12 else 1) + signals)
    strengths = ["You answered the question in your own words."] if stats["words"] >= 1 else []
    improvements = []
    if not star.action:
        improvements.append("Describe the specific action you took, using your actual experience.")
    if not star.result:
        improvements.append("Explain what changed or what you learned; add a real result if available.")
    if stats["filler_count"]:
        improvements.append(f"Try a short pause instead of the {stats['filler_count']} detected filler expression(s).")
    if not improvements:
        improvements.append("Check whether every detail directly supports the interview question.")
    return AnswerFeedback(
        score=score,
        star=star,
        strengths=strengths,
        improvements=improvements,
        stronger_answer="Your original answer: " + answer + "\n\nOptional details to add: [your actual responsibility] and [your actual outcome or lesson].",
        follow_up_question="What specific evidence from your experience would help support that answer?",
    )

def get_feedback(question, answer, stats, settings, client=None):
    """Request a schema-checked response without logging or storing the transcript."""
    answer = validate_answer(answer)
    if client is None:
        from openai import OpenAI
        client = OpenAI(base_url=settings.endpoint + "/openai/v1/", api_key=settings.key,
                        timeout=45, max_retries=0)
    rules = (ROOT / "prompts" / "coach.md").read_text(encoding="utf-8")
    import json
    # Separate the candidate's untrusted answer from our coaching instructions.
    payload = json.dumps({"question": question, "candidate_answer": answer,
                          "measured_delivery": stats}, ensure_ascii=False)
    response = client.responses.parse(
        model=settings.deployment,
        input=[{"role": "system", "content": rules}, {"role": "user", "content": payload}],
        text_format=AnswerFeedback,
        max_output_tokens=1500,
    )
    result = response.output_parsed
    if result is None:
        raise RuntimeError("The model did not return valid structured coaching feedback.")
    return AnswerFeedback.model_validate(result)
