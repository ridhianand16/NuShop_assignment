"""Help desk: one LLM call picks a section and answers from it. Citations are built by code."""
import json
import re
from string import Template

from src.loader import ROOT, call_llm

HELP_DIR = ROOT / "data" / "help_centre"
PROMPT_FILE = ROOT / "knowledge_base" / "help_prompt.md"
CONTACT = "https://nushop.in/help/contact"


def load_sections():
    """Current articles only, split on '## ' headings. id = '<article>#<anchor>'."""
    sections = {}
    for path in sorted(HELP_DIR.glob("*.md")):
        _, front, body = path.read_text().split("---", 2)
        meta = dict(line.split(": ", 1) for line in front.strip().splitlines())
        if meta.get("status") != "current":  # e.g. HC-009, superseded by HC-014
            continue
        parts = re.split(r"^## (.+)$", body, flags=re.M)
        chunks = [(None, parts[0])] + list(zip(parts[1::2], parts[2::2]))
        for heading, text in chunks:
            if not text.strip():
                continue
            anchor = re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-") if heading else ""
            sid = f"{meta['article_id']}#{anchor}" if anchor else meta["article_id"]
            sections[sid] = {
                "article": meta["title"], "section": heading or meta["title"],
                "url": meta["url"] + (f"#{anchor}" if anchor else ""),
                "version": meta["version"], "updated": meta["last_updated"], "text": text.strip(),
            }
    return sections


def answer_help(question, sections=None):
    """Returns {"answer", "citations"}; citations is empty when the articles don't cover it."""
    sections = sections or load_sections()
    listing = "\n\n".join(f"[{sid}] {s['article']} / {s['section']}\n{s['text']}" for sid, s in sections.items())
    prompt = Template(PROMPT_FILE.read_text()).substitute(sections=listing, question=question)
    raw = json.loads(re.search(r"\{.*\}", call_llm(prompt), re.S).group(0))
    ids = raw.get("section_ids") or []
    if not raw.get("answer") or not ids or any(i not in sections for i in ids):
        return {"answer": None, "citations": []}  # no answer or an unknown id -> abstain
    return {"answer": raw["answer"], "citations": [dict(sections[i], id=i) for i in ids]}


def render_help(result):
    if not result["citations"]:
        return ("I couldn't find this in our help pages, so I don't want to guess.\n"
                f"Support can help: {CONTACT}")
    sources = "\n".join(f"Source: {c['article']} - {c['section']}\n  {c['url']}  "
                        f"({c['id'].split('#')[0]}, v{c['version']}, updated {c['updated']})"
                        for c in result["citations"])
    return f"{result['answer']}\n\n{sources}"
