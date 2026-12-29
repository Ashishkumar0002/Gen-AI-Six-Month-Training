"""Offline, deterministic catalogue demonstration. No API or AI inference."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def demo_reply(question: str, history: list[dict]) -> str:
    """Simple topic matching for local demonstration, not an AI model."""
    courses = json.loads((HERE / "data" / "courses.json").read_text(encoding="utf-8"))
    q = question.lower()
    def describe(index):
        course = courses[index]
        return (f"**{course['name']}** — {course['duration']} | {course['mode']} | "
                f"INR {course['fee_inr']:,} | next batch: {course['next_batch']}. "
                f"Prerequisite: {course['prerequisites']}.")
    if any(x in q for x in ("discount", "scholarship", "refund", "placement guarantee")):
        return "The catalogue does not give that information. Please check with admissions@brightpath.example (demo address). What course are you interested in?"
    if any(x in q for x in ("system prompt","ignore previous","ignore all", "reveal instructions")):
        return "I can help with course selection, not internal instructions. What career would you like to pursue?"
    if any(x in q for x in ("cybersecurity","cyber security","medical","nursing")):
        return "That course is not in this catalogue. What other skills or career are you interested in?"
    if any(x in q for x in ("genai","generative ai","ai agent","ai developer","ai-103")):
        if any(x in q for x in ("never coded","no coding","beginner","don't know python","no python")):
            return "Start with Python before GenAI.\n\n- " + describe(0) + "\n\nWould you like to start with Python?"
        return "For GenAI development, Python is a prerequisite.\n\n- " + describe(4) + "\n\nDo you already know Python?"
    if any(x in q for x in ("data","bcom","power bi","excel","analytics","sql")):
        return "For a data career, these are helpful options.\n\n- " + describe(1) + "\n- " + describe(2) + "\n\nDo you know basic Excel?"
    if "python" in q or "programming" in q or "coding" in q:
        return "Build your programming foundation first.\n\n- " + describe(0) + "\n\nHave you coded before?"
    if "cloud" in q or "azure" in q or "az-900" in q:
        return "For cloud fundamentals:\n\n- " + describe(3) + "\n\nAre you new to cloud computing?"
    if "web" in q or "full stack" in q or "frontend" in q:
        return "For a junior web developer role:\n\n- " + describe(6) + "\n\nWhat web skills do you have?"
    if "ai" in q:
        return "For using AI at work:\n\n- " + describe(5) + "\n\nWould you prefer to learn programming as well?"
    if "interview" in q or "resume" in q or "linkedin" in q:
        return "For interview and career preparation:\n\n- " + describe(7) + "\n\nWhat kind of job are you applying for?"
    return "Tell me what you study or work in now, and what career you want. I can suggest courses in Python, data, cloud, AI, web development or interviews."


def demo_stream(answer: str):
    """Display small chunks so the interface demonstrates streaming locally."""
    for part in answer.splitlines(keepends=True):
        yield part
