"""Plain-language summary of an audited calculation: benchmark vs. what happened vs. deduction."""

import json
import os

from backend.services.document_parser import _call_llm, _parse_json_reply

MAX_ROWS_FOR_LLM = 60

SUMMARY_PROMPT = """You explain the result of an SLA audit to a business reader who is not technical.

You are given:
1. The SLA terms extracted from the contract (benchmarks, penalty rules, periods)
2. The SQL formula that was executed on the customer's data
3. The result rows produced by that formula

Write a clear explanation of every place where the SLA benchmark was missed and what deduction or credit applies.

Rules:
- Use ONLY numbers and facts that appear in the input. Never invent values.
- For each missed benchmark state: the benchmark (the SLA target), what actually happened (the measured value), and the deduction (amount, currency, and how it was calculated).
- If a period met the benchmark, you may list it with deduction "None".
- If there are no deductions at all, say so plainly in the headline.
- Use plain words. Avoid column names, SQL terms, and jargon where a simple word works.
- Each text field must be under 40 words.

Return ONLY a JSON object, no markdown, no backticks, no text outside it, in exactly this shape:
{
  "headline": "one sentence: the total deduction, or that the SLA was met",
  "items": [
    {"period": "...", "benchmark": "...", "what_happened": "...", "deduction": "..."}
  ],
  "total_deduction": "e.g. 50.00 USD, or None",
  "notes": "exclusions, assumptions, or missing data; empty string if none"
}"""


def _make_client():
    from anthropic import Anthropic
    api_key = os.getenv("ANTHROPIC_AUTH_TOKEN", "")
    base_url = os.getenv("ANTHROPIC_BASE_URL", "https://openrouter.ai/api")
    if not api_key:
        raise ValueError("ANTHROPIC_AUTH_TOKEN is not set in .env")
    return Anthropic(api_key=api_key, base_url=base_url)


def build_plain_summary(extracted_terms, sql_query: str, result: dict, cost_breakdowns: list) -> dict:
    """Ask the LLM for a plain-language summary grounded in the actual result rows."""
    rows = (result or {}).get("rows", []) or []
    columns = (result or {}).get("columns", []) or []
    terms_text = extracted_terms if isinstance(extracted_terms, str) else json.dumps(extracted_terms or {})

    payload = {
        "sla_terms": terms_text,
        "sql_formula": sql_query,
        "result_columns": columns,
        "result_rows": rows[:MAX_ROWS_FOR_LLM],
        "rows_not_shown": max(0, len(rows) - MAX_ROWS_FOR_LLM),
        "cost_totals": [
            {"cost_type": bd.get("cost_type"), "total": bd.get("calculated_value"), "currency": bd.get("currency")}
            for bd in cost_breakdowns
        ],
    }
    messages = [{
        "role": "user",
        "content": f"{SUMMARY_PROMPT}\n\n---\nINPUT:\n{json.dumps(payload, default=str, indent=2)}",
    }]

    client = _make_client()
    text, stop_reason = _call_llm(client, messages)
    summary = _parse_json_reply(text)
    summary["generated_by"] = "llm"
    return summary


def get_or_create_summary(calculation, db) -> dict:
    """Return the stored summary, generating and saving it on first use.

    Generation failures are returned as {"error": ...} and are not stored, so they can be retried.
    """
    if calculation.plain_summary:
        return calculation.plain_summary
    try:
        summary = build_plain_summary(
            extracted_terms=calculation.query.extracted_terms,
            sql_query=calculation.query.sql_query,
            result=calculation.raw_result_rows,
            cost_breakdowns=[
                {"cost_type": bd.cost_type, "calculated_value": bd.calculated_value, "currency": bd.currency}
                for bd in calculation.cost_breakdowns
            ],
        )
    except Exception as e:
        print(f"⚠️ Could not build plain-language summary: {type(e).__name__}: {e}")
        return {"error": f"{type(e).__name__}: {e}"}

    calculation.plain_summary = summary
    db.commit()
    return summary
