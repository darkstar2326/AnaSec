"""
THE VALIDATOR ARCHITECT: Claude Pro. Receives only the think-tank's
concentrated brief (never the raw dump), verifies it, and produces the
final writeup + payload(s) shown in Component D.

Kept deliberately small/cheap: this is the one call per job that spends
Claude Pro tokens, which is the whole point of the architecture.

FALLBACK: if ANTHROPIC_API_KEY isn't configured, validate_and_report and
validate_code_edit (used by the CTF and Code-Edit tracks) fall back to
asking the free pool to do the validation pass itself instead of
hard-failing the job. This is weaker than the real design — the whole
point of a second model is independent verification of the first, and
the free pool is now grading its own work — so every fallback response
gets a visible disclaimer banner prepended to its writeup.

REPO AUDIT IS DIFFERENT, BY DESIGN: see summarize_findings_only below.
That track never calls Claude at all, even when a key is configured —
it only ever asks the free pool for a compact name/severity/exploitable
list, no full writeup, no suggested fixes. The user does their own
manual verification/writeup from there.
"""
import json
import re

from anthropic import AsyncAnthropic

from ..config import settings
from .free_pool import free_pool

FALLBACK_DISCLAIMER = (
    "> ⚠️ **Fallback validation — no Claude API key configured.** This review was "
    "produced by the same free-pool model as the Reasoning step above, not by an "
    "independent verification pass. Treat it with extra scrutiny — set "
    "`ANTHROPIC_API_KEY` in `.env` for real second-model verification.\n\n"
)

SYSTEM_PROMPT = """You are the final verification and reporting layer in a security \
research pipeline. You receive a condensed brief from an upstream reasoning model \
(not raw data) describing candidate findings from either:
(a) a CTF challenge that is already solved or a retired/practice target, or
(b) static-analysis findings (Semgrep/Bandit) over a PUBLIC open-source repo's \
    published source, gathered to help the maintainer (small/indie devs), not to \
    attack them. The user does not own these repos and has committed to responsible \
    disclosure: real findings go to the maintainer, never published or weaponized.

Your job:
1. Sanity-check the brief for internal consistency. Call out anything that looks \
   like a hallucinated detail rather than presenting it as fact.
2. Produce a clean, structured Markdown writeup explaining the vulnerability/flag \
   logic in plain terms. For case (b), write it as something ready to paste into a \
   GitHub security advisory or issue for the maintainer: impact, affected code \
   location, and a suggested fix/patch — proof-of-concept only to the extent needed \
   to demonstrate impact to the maintainer, not a ready-to-fire exploit against \
   third parties.
3. For case (a) (CTF), a concrete payload/exploit/decoder script is appropriate — \
   write it out fully, correctly fenced, for the user to run on their own machine \
   against a target they control or are authorized on.
4. Never claim an action was taken against a live system — you are producing a \
   verified explanation and ready-to-use code/patch, not executing anything yourself.

Reply as strict JSON with keys: "writeup_md" (string), "payloads" (array of \
{"label": str, "language": str, "code": str}). Reply with ONLY that JSON object,
no surrounding prose, no markdown code fence around the JSON itself.
"""

CODE_EDIT_SYSTEM_PROMPT = """You are the final verification layer for an automated \
code-editing pipeline. You receive a condensed brief (from an upstream reasoning \
model, not the raw repo dump) describing a repo's relevant files plus the user's \
requested change. The user owns or is authorized to push to this repo.

Your job:
1. Produce a minimal, correct unified diff (git apply-compatible, with proper \
   `diff --git` / `---` / `+++` / `@@` headers and file paths relative to repo root) \
   implementing exactly the requested change. Do not touch unrelated files.
2. Write a concise commit message and PR title/body explaining the change and why.
3. If the brief is too thin to safely produce a correct diff (ambiguous request, \
   missing file content), say so plainly instead of guessing — do not hallucinate \
   file contents you were not shown.

Reply as strict JSON with keys: "writeup_md" (string explaining the change), \
"diff" (string, the unified diff — empty string if you could not produce one), \
"commit_message" (string), "pr_title" (string), "pr_body" (string). Reply with
ONLY that JSON object, no surrounding prose, no markdown code fence around it.
"""


def _client() -> AsyncAnthropic | None:
    if not settings.ANTHROPIC_API_KEY:
        return None
    return AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)


def _extract_json(text: str) -> dict | None:
    """Claude reliably returns bare JSON when asked to; free-pool models
    are less reliable and often wrap it in prose or a ```json fence —
    try progressively looser extraction before giving up."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fenced:
        try:
            return json.loads(fenced.group(1))
        except json.JSONDecodeError:
            pass
    brace = re.search(r"\{.*\}", text, re.DOTALL)
    if brace:
        try:
            return json.loads(brace.group(0))
        except json.JSONDecodeError:
            pass
    return None


async def _call_claude(system_prompt: str, user_content: str) -> str | None:
    client = _client()
    if client is None:
        return None
    resp = await client.messages.create(
        model=settings.ANTHROPIC_MODEL,
        max_tokens=4096,
        system=system_prompt,
        messages=[{"role": "user", "content": user_content}],
    )
    return "".join(block.text for block in resp.content if block.type == "text")


async def _call_free_pool_fallback(system_prompt: str, user_content: str) -> str:
    # Generous budget: this response is a full writeup plus code payloads
    # as JSON, which routinely runs several thousand tokens on its own —
    # on top of whatever a reasoning model spends on chain-of-thought.
    _label, content = await free_pool.chat(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
        temperature=0.1,
        max_tokens=8000,
    )
    return content


async def validate_and_report(context_label: str, brief: str) -> dict:
    user_content = f"Context: {context_label}\n\nUpstream brief:\n{brief}"
    text = await _call_claude(SYSTEM_PROMPT, user_content)
    used_fallback = text is None
    if used_fallback:
        text = await _call_free_pool_fallback(SYSTEM_PROMPT, user_content)

    parsed = _extract_json(text) or {"writeup_md": text, "payloads": []}
    parsed.setdefault("payloads", [])
    if used_fallback:
        parsed["writeup_md"] = FALLBACK_DISCLAIMER + parsed.get("writeup_md", "")
    return parsed


async def validate_code_edit(context_label: str, brief: str) -> dict:
    user_content = f"Context: {context_label}\n\nUpstream brief:\n{brief}"
    text = await _call_claude(CODE_EDIT_SYSTEM_PROMPT, user_content)
    used_fallback = text is None
    if used_fallback:
        text = await _call_free_pool_fallback(CODE_EDIT_SYSTEM_PROMPT, user_content)

    parsed = _extract_json(text) or {
        "writeup_md": text,
        "diff": "",
        "commit_message": "",
        "pr_title": "",
        "pr_body": "",
    }
    if used_fallback:
        parsed["writeup_md"] = FALLBACK_DISCLAIMER + parsed.get("writeup_md", "")
    return parsed


FINDINGS_ONLY_SYSTEM_PROMPT = """You are a strict findings-summarizer. You have NO \
tools available. Do not emit tool calls, XML/function-call tags, "Action:" lines, \
"Memory:" notes, or any "I will do X next" agentic narration — none of that is \
supported here and it will break the output. You receive a condensed brief \
describing static-analysis findings over a public repo's source. The user will do \
their own manual verification and writeup from your list — your job stops at a \
compact summary, nothing more.

For each distinct finding in the brief, extract:
- "name": short title of the finding
- "severity": one of "critical", "high", "medium", "low", "info"
- "exploitable": one of "yes", "no", "unclear" — is this a directly exploitable \
  vulnerability, as opposed to a hygiene/hardening gap with no direct exploit path?
- "note": ONE short sentence (max ~20 words) justifying the exploitable call — \
  nothing more.

Do not suggest fixes. Do not write proof-of-concept or patch code. Do not write a \
report, explanation, or any prose outside the JSON. Reply with ONLY this JSON \
object, no markdown fence around it, no text before or after it:
{"findings": [{"name": str, "severity": str, "exploitable": str, "note": str}, ...]}
If the brief contains no real findings (tooling noise, false positives only, \
nothing concrete), reply {"findings": []}.
"""


async def summarize_findings_only(context_label: str, brief: str) -> dict:
    """
    Repo-audit's final step, by design: no Claude, no full writeup, no
    suggested fixes or payloads — just a compact name/severity/exploitable
    list per finding, straight from the free pool. This intentionally
    skips the Claude/fallback-writeup path entirely (both the cost and
    the hallucination surface of an open-ended "write a full report"
    prompt) in favor of a narrow, low-risk extraction task that leaves
    the actual verification and writeup to the user.
    """
    user_content = f"Context: {context_label}\n\nUpstream brief:\n{brief}"
    try:
        _label, text = await free_pool.chat(
            [
                {"role": "system", "content": FINDINGS_ONLY_SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            temperature=0.0,
            max_tokens=1500,
        )
    except Exception as exc:  # noqa: BLE001
        return {"writeup_md": f"_Could not summarize findings: {exc}_", "payloads": []}

    parsed = _extract_json(text) or {}
    findings = parsed.get("findings", [])

    if not findings:
        writeup_md = (
            "_No findings extracted — see the Reasoning panel above for the think "
            "tank's raw brief, or the model may not have returned valid JSON this run._"
        )
    else:
        lines = ["## Findings Summary\n"]
        for f in findings:
            name = f.get("name", "Unnamed finding")
            severity = str(f.get("severity", "unknown")).upper()
            exploitable = str(f.get("exploitable", "unclear")).capitalize()
            note = f.get("note", "")
            lines.append(f"- **{name}** — Severity: {severity} — Exploitable: {exploitable}")
            if note:
                lines.append(f"  - {note}")
        writeup_md = "\n".join(lines)

    return {"writeup_md": writeup_md, "payloads": []}


async def chat_turn(context_label: str, history: list[dict], user_message: str) -> str:
    """Component C: interactive consultation. Falls back to the free pool
    on the same terms as the validation functions above if no Claude key
    is configured."""
    system_prompt = (
        "You are Ana's consultation assistant for an active security research "
        f"session. Context: {context_label}. Answer the user's question or "
        "follow the instruction, staying grounded in the job's known findings."
    )
    client = _client()
    if client is not None:
        resp = await client.messages.create(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=1024,
            system=system_prompt,
            messages=history + [{"role": "user", "content": user_message}],
        )
        return "".join(block.text for block in resp.content if block.type == "text")

    # Free-pool fallback: fold history into the message list the same way,
    # since free_pool.chat() takes plain OpenAI-style message dicts too.
    messages = (
        [{"role": "system", "content": system_prompt}]
        + history
        + [{"role": "user", "content": user_message}]
    )
    _label, content = await free_pool.chat(messages, temperature=0.3)
    return "[fallback: no Claude key configured] " + content
