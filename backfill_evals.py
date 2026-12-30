"""Evaluates saved drafts that have no evaluation yet. Changes only the 'evaluation' field."""
import time

from agent import build_context, db
from evals import evaluate_draft

query = {"draft_text": {"$exists": True}, "evaluation": {"$exists": False},
         "company": {"$nin": ["Unknown", "", None]}}

for lead in list(db.crm_leads.find(query).limit(20)):
    context, internal = build_context(lead)
    result = evaluate_draft(lead["draft_text"], context, internal)
    if result["factuality"] == "not evaluated":
        raise SystemExit("Judge could not run. Try again later.")
    db.crm_leads.update_one({"_id": lead["_id"]}, {"$set": {"evaluation": result}})
    print(f"{lead['company']}: {'passed' if result['passed'] else 'FLAGGED'}")
    time.sleep(5)
