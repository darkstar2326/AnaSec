"""
THE THINK TANKS: consume the raw worker dump (semgrep/bandit/nmap/crypto
output) on the free pool, reason through it at length, and distill it into
a small, high-signal brief. This is the layer that absorbs the token-heavy
reasoning so Claude only ever sees a concentrated summary.
"""
from .free_pool import free_pool

SYSTEM_PROMPT = """You are a security reasoning engine operating as the first-pass \
analyst in a two-stage pipeline. You receive raw tool output (static analysis, \
network scans, decoded data, file dumps). Your job:

1. Think through the findings exhaustively and explicitly — you are the only \
   layer that gets to be verbose, so use the space.
2. Identify genuine candidate vulnerabilities / flags / leads. Discard noise.
3. Produce a SHORT final brief (under 400 words) for a second model who will \
   not see your reasoning or the raw dump — only your brief. Make it dense, \
   concrete, and actionable: file:line references, specific function names, \
   exact byte offsets, decoded strings, suspected vuln classes.

Format your reply as:
<reasoning>
... your full chain of thought ...
</reasoning>
<brief>
... the concentrated summary for the validator ...
</brief>
"""


def _split(raw: str) -> tuple[str, str]:
    reasoning, brief = raw, raw
    if "<reasoning>" in raw and "</reasoning>" in raw:
        reasoning = raw.split("<reasoning>", 1)[1].split("</reasoning>", 1)[0].strip()
    if "<brief>" in raw and "</brief>" in raw:
        brief = raw.split("<brief>", 1)[1].split("</brief>", 1)[0].strip()
    else:
        brief = raw[-1500:]
    return reasoning, brief


async def reason_over_dump(context_label: str, raw_dump: str) -> dict:
    """
    Returns {"provider": str, "reasoning": str, "brief": str}
    """
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Context: {context_label}\n\nRaw worker output:\n{raw_dump[:40000]}",
        },
    ]
    # Generous budget: this is the one step that's deliberately verbose
    # (full reasoning + a brief), and reasoning models spend real tokens on
    # chain-of-thought before ever reaching the <brief> section.
    provider, content = await free_pool.chat(messages, temperature=0.2, max_tokens=6000)
    reasoning, brief = _split(content)
    return {"provider": provider, "reasoning": reasoning, "brief": brief}
