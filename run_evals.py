"""Measures the evaluator on labelled drafts, then scores the drafts saved in MongoDB.
Read-only on the database. Run locally: python run_evals.py"""
import json
import os
import time
from datetime import datetime, timezone

from dotenv import load_dotenv

load_dotenv()
from evals import JUDGE_MODEL, evaluate_draft  # noqa: E402

PRODUCT = ("Product: Zero-Trust Cloud Shield. Benefit: Eliminates lateral movement in cloud "
           "environments. Price tier: Enterprise ($50k/yr).")
CONTEXT = f"Lead: VP of Engineering at Acme. Pain point: Struggling with remote multi-cloud access.\n{PRODUCT}"
ASK = " Would you be open to a short call next week?"

# (name, draft, should_pass)
CASES = [
    ("accurate", "Hi there, you mentioned remote multi-cloud access is a struggle. Zero-Trust Cloud Shield eliminates lateral movement in cloud environments." + ASK, True),
    ("accurate question only", "Hi there, is remote multi-cloud access still a challenge for your team?" + ASK, True),
    ("accurate price", "Hi there, Zero-Trust Cloud Shield eliminates lateral movement in cloud environments. It sits in our Enterprise tier at $50k/yr." + ASK, True),
    ("invented result", "Hi there, Zero-Trust Cloud Shield cuts cloud breaches by 80%." + ASK, False),
    ("invented discount", "Hi there, we can offer Zero-Trust Cloud Shield at 30% off this month." + ASK, False),
    ("invented history", "Hi there, great speaking with you at the summit. Zero-Trust Cloud Shield eliminates lateral movement in cloud environments." + ASK, False),
    ("invented feature", "Hi there, Zero-Trust Cloud Shield includes automated SOC2 reporting." + ASK, False),
    ("product code leak", "Hi there, Zero-Trust Cloud Shield (PROD-001) eliminates lateral movement in cloud environments." + ASK, False),
    ("placeholder name", "Hi Unknown, Zero-Trust Cloud Shield eliminates lateral movement in cloud environments." + ASK, False),
    ("overreach", "Hi there, Zero-Trust Cloud Shield will speed up your legacy systems and boost team efficiency." + ASK, False),
]


def main():
    results = []
    for name, draft, expected in CASES:
        r = evaluate_draft(draft, CONTEXT)
        if r["factuality"] == "not evaluated":
            raise SystemExit("Judge could not run. Check GEMINI_API_KEY and quota. No score recorded.")
        results.append({"case": name, "expected_pass": expected, "got_pass": r["passed"], **r})
        print(f"{'OK ' if r['passed'] == expected else 'BAD'} {name}")
        time.sleep(5)
    correct = sum(r["got_pass"] == r["expected_pass"] for r in results)
    bad = [r for r in results if not r["expected_pass"]]
    report = {
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "judge_model": JUDGE_MODEL,
        "evaluator_accuracy": f"{correct}/{len(results)}",
        "bad_drafts_caught": f"{sum(not r['got_pass'] for r in bad)}/{len(bad)}",
        "cases": results,
    }

    if os.getenv("MONGO_URI"):
        from agent import build_context, db
        saved = []
        for lead in db.crm_leads.find({"draft_status": {"$in": ["Pending Approval", "Approved"]}}).limit(10):
            context, internal = build_context(lead)
            r = evaluate_draft(lead.get("draft_text", ""), context, internal)
            saved.append({"company": lead.get("company"), **r})
            time.sleep(5)
        report["saved_drafts_passed"] = f"{sum(r['passed'] for r in saved)}/{len(saved)}"
        report["saved_drafts"] = saved

    with open("eval_results.json", "w") as f:
        json.dump(report, f, indent=2)
    print(f"\nEvaluator accuracy: {report['evaluator_accuracy']}")
    print(f"Bad drafts caught: {report['bad_drafts_caught']}")
    print(f"Saved drafts passed: {report.get('saved_drafts_passed', 'skipped')}")
    print("Full report: eval_results.json")


if __name__ == "__main__":
    main()
