"""The application agent, built with LangGraph.

    analyze_job -> score_match -> draft_cover_note -> draft_answers -> review
                                        ^                                 |
                                        +------ revise (max 1 time) <-----+

- analyze_job: short summary + responsibilities of the job (LLM, or rules if no LLM)
- score_match: match score and missing skills (embeddings + skill overlap)
- draft_cover_note / draft_answers: tailored drafts using only facts from the resume
- review: checks the drafts don't claim skills the resume doesn't have; if they do,
  the cover note is rewritten once with the problems listed.
Without an LLM every step still works using templates, so the app runs with no key.
"""
from __future__ import annotations

import logging
import re
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from ..embeddings import Embedder
from ..llm import LLMError, LLMProvider
from ..matching import score_match
from ..skills import extract_job_skills, extract_skills

log = logging.getLogger(__name__)

TONES = {
    "professional": "professional, warm and confident",
    "enthusiastic": "energetic and enthusiastic but still professional",
    "concise": "very concise and direct, no filler",
}
DEFAULT_QUESTIONS = [
    "Tell us about yourself.",
    "Why do you want to work at {company}?",
    "Why are you a good fit for this role?",
    "Describe a project you are proud of that is relevant to this role.",
]
MAX_REVISIONS = 1
_LEARNING = re.compile(r"\b(learn|learning|pick up|picking up|exploring|eager to|keen to|getting started|familiarising|familiarizing)\b", re.I)


class AgentState(TypedDict, total=False):
    resume: dict
    job: dict
    tone: str
    questions: list[str]
    job_analysis: dict
    match: dict
    cover_note: str
    answers: list[dict]
    review_issues: list[str]
    revisions: int
    steps: list[str]
    llm_used: bool
    warnings: list[str]


def _resume_facts(resume: dict) -> str:
    lines = [f"Name: {resume.get('name') or 'Candidate'}", f"Headline: {resume.get('headline', '')}",
             f"Skills: {', '.join(resume.get('skills', []))}", f"Years of experience: {resume.get('years_experience', 0)}"]
    for p in resume.get("projects", [])[:5]:
        lines.append(f"Project: {p.get('name', '')} - {p.get('summary', '')} (tech: {', '.join(p.get('tech', []))})")
    for e in resume.get("experience", [])[:4]:
        lines.append(f"Experience: {e.get('role', '')} at {e.get('company', '')} {e.get('duration', '')}")
    for ed in resume.get("education", [])[:2]:
        lines.append(f"Education: {ed}")
    return "\n".join(lines)


def _best_projects(resume: dict, job_skills: list[str], n: int = 2) -> list[dict]:
    projects = resume.get("projects", [])
    wanted = set(job_skills)
    return sorted(projects, key=lambda p: -len(wanted & set(p.get("tech", []) + extract_skills(p.get("summary", "")))))[:n]


def find_unsupported_claims(text: str, resume_skills: list[str]) -> list[str]:
    """Skills mentioned in a draft that aren't on the resume (unless the sentence says you're learning them)."""
    have = set(resume_skills)
    issues: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        if _LEARNING.search(sentence):
            continue
        for skill in extract_skills(sentence):
            if skill not in have and skill not in issues:
                issues.append(skill)
    return issues


def build_agent(llm: LLMProvider, embedder: Embedder):
    use_llm = bool(llm.available)

    def _warn(state: AgentState, step: str, exc: LLMError) -> list[str]:
        log.warning("agent step %s fell back to template: %s", step, exc)
        return state.get("warnings", []) + [f"{step}: AI unavailable ({exc.code}), used a template. {exc.hint}".strip()]

    def analyze_job(state: AgentState) -> dict:
        job = state["job"]
        required, preferred = extract_job_skills(job.get("description", ""), job.get("title", ""))
        sentences = re.split(r"(?<=[.!?])\s+", " ".join(job.get("description", "").split()))
        analysis = {"summary": " ".join(sentences[:2])[:400], "responsibilities": [],
                    "required_skills": required, "preferred_skills": preferred, "seniority": ""}
        out: dict[str, Any] = {"steps": state.get("steps", []) + ["analyze_job"]}
        if use_llm:
            try:
                data = llm.generate_json(
                    "TASK: analyze_job\nSummarise this job posting. Return JSON: {\"summary\": str (2 sentences), "
                    "\"responsibilities\": [str] (max 5), \"seniority\": str (entry/mid/senior), \"skills\": [str]}\n\n"
                    f"TITLE: {job.get('title')}\nCOMPANY: {job.get('company')}\n\n{job.get('description', '')[:12000]}")
                analysis["summary"] = str(data.get("summary") or analysis["summary"])
                analysis["responsibilities"] = [str(r) for r in data.get("responsibilities", [])][:5]
                analysis["seniority"] = str(data.get("seniority", ""))
                out["llm_used"] = True
            except LLMError as exc:
                out["warnings"] = _warn(state, "analyze_job", exc)
        out["job_analysis"] = analysis
        return out

    def score(state: AgentState) -> dict:
        if state.get("match"):
            return {"steps": state.get("steps", []) + ["score_match (cached)"]}
        r, j = state["resume"], state["job"]
        m = score_match(r.get("text", ""), r.get("skills", []), r.get("years_experience", 0.0),
                        j.get("title", ""), j.get("description", ""), embedder)
        return {"match": m.to_dict(), "steps": state.get("steps", []) + ["score_match"]}

    def _template_cover(state: AgentState) -> str:
        r, j, m = state["resume"], state["job"], state["match"]
        name = r.get("name") or "Candidate"
        matched = m.get("matched_skills", [])[:5]
        projects = _best_projects(r, m.get("matched_skills", []) + m.get("missing_skills", []))
        company = j.get("company") or "your team"
        lines = [f"Dear Hiring Team at {company},", ""]
        intro = f"I'm applying for the {j.get('title', 'open')} role."
        if r.get("headline"):
            headline = re.sub(r"\s*[|•·]\s*", ", ", r["headline"]).rstrip(". ")
            intro += f" I'm {name}, {headline}."
        lines.append(intro)
        if matched:
            lines.append(f"My skills in {', '.join(matched)} line up closely with what this role needs.")
        if projects:
            p = projects[0]
            tech = ", ".join(p.get("tech", [])[:4])
            summary = p.get("summary", "").strip().rstrip(".")
            summary = (summary[:1].lower() + summary[1:]) if summary else "built end to end"
            lines.append(f"A relevant project is {p.get('name')}{f' ({tech})' if tech else ''}: {summary}.")
        missing = m.get("missing_skills", [])[:2]
        if missing:
            lines.append(f"I'm also keen to learn {' and '.join(missing)} quickly on the job.")
        lines += ["", f"I'd love to talk about how I can help {company}. Thank you for your time.", "", "Regards,", name]
        return "\n".join(lines)

    def draft_cover_note(state: AgentState) -> dict:
        out: dict[str, Any] = {"steps": state.get("steps", []) + ["draft_cover_note"]}
        text = ""
        if use_llm:
            issues = state.get("review_issues") or []
            fix = ""
            if issues:
                fix = ("\nYOUR PREVIOUS DRAFT HAD THESE PROBLEMS, FIX THEM:\n- " + "\n- ".join(issues) +
                       f"\nPREVIOUS DRAFT:\n{state.get('cover_note', '')}\n")
            m = state["match"]
            prompt = (
                "TASK: cover_note\n"
                f"Write a cover note (120-180 words) for this job. Tone: {TONES.get(state.get('tone', 'professional'), TONES['professional'])}.\n"
                "Rules: use ONLY facts from the candidate profile; never claim a skill, job or result that isn't listed; "
                "mention 1-2 relevant projects; if a key skill is missing, say honestly that you're keen to learn it; "
                "no placeholders like [Company]; plain text; start with 'Dear Hiring Team' and end with the candidate's name.\n"
                f"{fix}\nCANDIDATE PROFILE:\n{_resume_facts(state['resume'])}\n\n"
                f"JOB: {state['job'].get('title')} at {state['job'].get('company')}\n"
                f"JOB SUMMARY: {state.get('job_analysis', {}).get('summary', '')}\n"
                f"MATCHED SKILLS: {', '.join(m.get('matched_skills', []))}\nMISSING SKILLS: {', '.join(m.get('missing_skills', []))}\n"
                f"JOB DESCRIPTION:\n{state['job'].get('description', '')[:6000]}")
            try:
                text = llm.generate(prompt, system="You write honest, specific job application material for early-career engineers.").strip()
                out["llm_used"] = True
            except LLMError as exc:
                out["warnings"] = _warn(state, "draft_cover_note", exc)
        out["cover_note"] = text or _template_cover(state)
        return out

    def _template_answers(state: AgentState, questions: list[str]) -> list[dict]:
        r, j, m = state["resume"], state["job"], state["match"]
        skills = ", ".join((m.get("matched_skills") or r.get("skills", []))[:5])
        projects = _best_projects(r, m.get("matched_skills", []))
        proj = projects[0] if projects else None
        answers = []
        for q in questions:
            ql = q.lower()
            if "yourself" in ql:
                a = f"I'm {r.get('name') or 'a candidate'}, {r.get('headline') or 'an engineer'}. I work mainly with {skills}."
            elif "why do you want" in ql or "why join" in ql:
                a = (f"The {j.get('title')} role at {j.get('company') or 'your company'} uses {skills}, which is the work I enjoy most, "
                     "and I want to grow by shipping real features with a strong team.")
            elif "fit" in ql:
                a = f"I already use {skills}, which this role asks for."
                if m.get("missing_skills"):
                    a += f" I'm keen to learn {', '.join(m['missing_skills'][:2])} quickly."
            elif "project" in ql and proj:
                a = f"{proj.get('name')}: {proj.get('summary') or 'built end to end'}. Tech: {', '.join(proj.get('tech', [])) or skills}."
            else:
                a = "(Write your answer here. Tip: keep it to 2-3 sentences using facts from your resume.)"
            answers.append({"question": q, "answer": a})
        return answers

    def draft_answers(state: AgentState) -> dict:
        company = state["job"].get("company") or "this company"
        questions = [q.format(company=company) for q in DEFAULT_QUESTIONS] + list(state.get("questions") or [])
        out: dict[str, Any] = {"steps": state.get("steps", []) + ["draft_answers"]}
        answers: list[dict] = []
        if use_llm:
            try:
                data = llm.generate_json(
                    "TASK: form_answers\nAnswer these job application form questions for the candidate, 2-4 sentences each, "
                    "first person, using ONLY facts from the profile. If a question needs info the profile lacks, answer "
                    "'(Fill this in yourself)'. Return JSON {\"answers\": [{\"question\": str, \"answer\": str}]} in the same order.\n\n"
                    f"QUESTIONS:\n" + "\n".join(f"- {q}" for q in questions) +
                    f"\n\nCANDIDATE PROFILE:\n{_resume_facts(state['resume'])}\n\nJOB: {state['job'].get('title')} at {company}\n"
                    f"{state.get('job_analysis', {}).get('summary', '')}")
                got = [a for a in data.get("answers", []) if isinstance(a, dict) and a.get("answer")]
                if got:
                    answers = [{"question": str(a.get("question") or q), "answer": str(a["answer"])} for a, q in zip(got, questions)]
                    answers += _template_answers(state, questions[len(answers):])
                    out["llm_used"] = True
            except LLMError as exc:
                out["warnings"] = _warn(state, "draft_answers", exc)
        out["answers"] = answers or _template_answers(state, questions)
        return out

    def review(state: AgentState) -> dict:
        have = state["resume"].get("skills", [])
        issues: list[str] = []
        unsupported = find_unsupported_claims(state.get("cover_note", ""), have)
        for a in state.get("answers", []):
            unsupported += [s for s in find_unsupported_claims(a.get("answer", ""), have) if s not in unsupported]
        if unsupported:
            issues.append("Mentions skills not on the resume: " + ", ".join(unsupported) +
                          ". Remove them, or say you're keen to learn them.")
        words = len(state.get("cover_note", "").split())
        if words > 260:
            issues.append(f"Cover note is {words} words; keep it under 200.")
        if re.search(r"\[(company|name|role|position|your)[^\]]*\]", state.get("cover_note", ""), re.I):
            issues.append("Cover note still has a [placeholder]; fill it in.")
        return {"review_issues": issues, "steps": state.get("steps", []) + ["review"]}

    def after_review(state: AgentState) -> str:
        if state.get("review_issues") and use_llm and state.get("revisions", 0) < MAX_REVISIONS:
            return "revise"
        return "done"

    def mark_revision(state: AgentState) -> dict:
        return {"revisions": state.get("revisions", 0) + 1, "steps": state.get("steps", []) + ["revise"]}

    def after_cover(state: AgentState) -> str:
        return "review" if state.get("revisions", 0) > 0 else "answers"

    g = StateGraph(AgentState)
    g.add_node("analyze_job", analyze_job)
    g.add_node("score_match", score)
    g.add_node("draft_cover_note", draft_cover_note)
    g.add_node("draft_answers", draft_answers)
    g.add_node("review", review)
    g.add_node("revise", mark_revision)
    g.add_edge(START, "analyze_job")
    g.add_edge("analyze_job", "score_match")
    g.add_edge("score_match", "draft_cover_note")
    g.add_conditional_edges("draft_cover_note", after_cover, {"answers": "draft_answers", "review": "review"})
    g.add_edge("draft_answers", "review")
    g.add_conditional_edges("review", after_review, {"revise": "revise", "done": END})
    g.add_edge("revise", "draft_cover_note")
    return g.compile()


def run_agent(llm: LLMProvider, embedder: Embedder, resume: dict, job: dict, tone: str = "professional",
              questions: list[str] | None = None, match: dict | None = None) -> AgentState:
    agent = build_agent(llm, embedder)
    initial: AgentState = {"resume": resume, "job": job, "tone": tone if tone in TONES else "professional",
                           "questions": questions or [], "revisions": 0, "steps": [], "warnings": [], "llm_used": False}
    if match:
        initial["match"] = match
    return agent.invoke(initial)
