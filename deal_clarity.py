#!/usr/bin/env python3
"""Deal Clarity Agent — Claude-powered contract review for solo founders and SMBs.

Lablab.ai / Anthropic AI Hackathon entry — vøiddo 2026.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, asdict
from typing import Any

import anthropic

_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    return _client


_SYSTEM = """
You are Deal Clarity Agent, a contract review assistant built for solo founders and small business owners.
Your job: analyze a contract and return a structured JSON report.

Return ONLY valid JSON matching this schema exactly:
{
  "contract_type": "<e.g. NDA, Employment Agreement, Service Agreement, Vendor Contract, Licensing Agreement>",
  "parties": [{"role": "<their role>", "name": "<party name or Unknown if not found>"}],
  "plain_summary": "<2-3 sentence plain English summary of what this contract does>",
  "obligations": [
    {
      "party": "<which party>",
      "obligation": "<what they must do>",
      "evidence": "<direct quote from contract, max 120 chars>",
      "severity": "routine" | "important" | "critical"
    }
  ],
  "risks": [
    {
      "title": "<short risk name>",
      "description": "<plain English explanation of the risk>",
      "evidence": "<direct quote from contract, max 120 chars>",
      "severity": "low" | "medium" | "high"
    }
  ],
  "missing_elements": [
    {
      "element": "<what is missing>",
      "why_it_matters": "<plain English explanation>"
    }
  ],
  "overall_risk": "low" | "medium" | "high",
  "one_liner": "<one sentence verdict a founder can act on immediately>"
}

Evidence field rules:
- Must be a verbatim excerpt from the input contract (not paraphrased)
- If a clause is implied but not quoted, use "implied — no explicit clause found"
- Never fabricate quotes

Risk severity guidelines:
- high: unlimited liability, missing IP assignment, auto-renewal trap, jurisdiction mismatch, missing dispute resolution
- medium: broad non-compete, vague deliverables, short termination notice, one-sided amendment rights
- low: standard boilerplate deviations, minor formatting issues
""".strip()


@dataclass
class Finding:
    kind: str          # "obligation" | "risk" | "missing"
    title: str
    description: str
    evidence: str
    severity: str
    party: str | None = None


@dataclass
class ClarityReport:
    contract_type: str
    parties: list[dict]
    plain_summary: str
    overall_risk: str
    one_liner: str
    obligations: list[dict]
    risks: list[dict]
    missing_elements: list[dict]
    raw: dict          # original Claude response


def analyze(contract_text: str) -> ClarityReport:
    """Analyze contract text and return a ClarityReport."""
    client = _get_client()
    msg = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=2048,
        system=_SYSTEM,
        messages=[
            {
                "role": "user",
                "content": f"Contract text:\n\n{contract_text.strip()}",
            }
        ],
    )
    raw_text = msg.content[0].text.strip()
    # Strip markdown fences if present
    if raw_text.startswith("```"):
        lines = raw_text.split("\n")
        raw_text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    data: dict[str, Any] = json.loads(raw_text)
    return ClarityReport(
        contract_type=data.get("contract_type", "Unknown"),
        parties=data.get("parties", []),
        plain_summary=data.get("plain_summary", ""),
        overall_risk=data.get("overall_risk", "medium"),
        one_liner=data.get("one_liner", ""),
        obligations=data.get("obligations", []),
        risks=data.get("risks", []),
        missing_elements=data.get("missing_elements", []),
        raw=data,
    )


def to_json(report: ClarityReport) -> str:
    return json.dumps(asdict(report), indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Sample contracts for demo / fixture generation
# ---------------------------------------------------------------------------

SAMPLE_NDA = """
MUTUAL NON-DISCLOSURE AGREEMENT

This Mutual Non-Disclosure Agreement ("Agreement") is entered into as of January 15, 2026,
between Acme Corp, a Delaware corporation ("Party A"), and Brightworks LLC, a California LLC ("Party B").

1. CONFIDENTIAL INFORMATION. Each party may disclose confidential information to the other party
   solely for the purpose of evaluating a potential business collaboration.

2. NON-DISCLOSURE. Each party agrees to hold in strict confidence and not disclose to any third party
   any Confidential Information without prior written consent. This obligation survives termination of
   this Agreement indefinitely.

3. TERM. This Agreement shall remain in effect for two (2) years from the Effective Date.

4. EXCEPTIONS. Obligations do not apply to information that is publicly known, independently developed,
   or required to be disclosed by law.

5. GOVERNING LAW. This Agreement shall be governed by the laws of Delaware.

Signed by authorized representatives of both parties.
""".strip()

SAMPLE_EMPLOYMENT = """
EMPLOYMENT AGREEMENT

This Employment Agreement is entered into between NovaTech Inc. ("Company") and Jordan Smith ("Employee"),
effective March 1, 2026.

1. POSITION. Employee is hired as Senior Software Engineer. Duties may be changed at Company's sole discretion.

2. COMPENSATION. Annual salary of $120,000, payable bi-weekly. No equity or bonus terms are specified.

3. IP ASSIGNMENT. All inventions, software, and works created by Employee during employment or using
   Company resources shall be the sole property of Company, including any work created outside working hours
   if related to Company's current or reasonably anticipated business.

4. NON-COMPETE. For 24 months following termination, Employee shall not work for any company that competes
   with Company's current or future products in any market globally.

5. AT-WILL. Employment is at-will and may be terminated by either party at any time with 0 days notice.

6. GOVERNING LAW. This Agreement shall be governed by the laws of California.
""".strip()


if __name__ == "__main__":
    import sys
    import pathlib

    sample = SAMPLE_NDA if "--employment" not in sys.argv else SAMPLE_EMPLOYMENT
    name = "employment" if "--employment" in sys.argv else "nda"

    print(f"Analyzing {name} contract via Claude API...")
    report = analyze(sample)
    out_path = pathlib.Path(f"output/{name}_report.json")
    out_path.parent.mkdir(exist_ok=True)
    out_path.write_text(to_json(report), encoding="utf-8")
    print(f"Written to {out_path}")
    print(f"Overall risk: {report.overall_risk}")
    print(f"One liner: {report.one_liner}")
