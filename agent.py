 
import os
import re
import time
from pymongo import MongoClient
from google import genai
from google.genai import types
from dotenv import load_dotenv

# 1. Load the secret credentials from your .env file
load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not MONGO_URI or not GEMINI_API_KEY:
    print(" Error: Missing API keys in .env file.")
    exit()

# 2. Connect to the Cloud Database (MongoDB)
client = MongoClient(MONGO_URI)
db = client.salescatalyst

# 3. Connect to the Brain (Gemini 3)
ai_client = genai.Client(api_key=GEMINI_API_KEY)


def get_lead(lead_id: str) -> str:
    """Fetches one CRM lead by its lead_id."""
    return str(db.crm_leads.find_one({"lead_id": lead_id}, {"_id": 0}))

def get_stalled_leads() -> str:
    """Fetches up to 10 CRM leads with a 'Stalled' status."""
    return str(list(db.crm_leads.find({"status": "Stalled"}, {"_id": 0}).limit(10)))

def check_inbound_emails(lead_id: str = "") -> str:
    """Returns unread inbound emails. Pass lead_id to see only that lead's messages."""
    query = {"status": "Unread"}
    if lead_id:
        query["lead_id"] = lead_id
    return str(list(db.inbound_emails.find(query, {"_id": 0})))

ROLE_ALIASES = {
    "chief technology officer": "CTO",
    "vp of engineering": "VP of Engineering",
    "it director": "IT Director",
    "director of it operations": "IT Director",
    "chief information security officer": "CISO",
}

def get_inventory_for_audience(target_role: str) -> str:
    """Fetches in-stock products for a target audience role (e.g. 'CTO')."""
    role = ROLE_ALIASES.get(target_role.strip().lower(), target_role.strip())
    products = list(db.inventory.find(
        {"target_audience": {"$regex": re.escape(role), "$options": "i"}, "in_stock": True},
        {"_id": 0}
    ))
    return str(products) if products else "No matching product. Do not name or invent one."

def check_draft(email_draft: str, lead_pain_point: str) -> bool:
    """Basic keyword check: draft is not trivially short and mentions the pain point.
    This is NOT a factuality or PII evaluation; a human must review every draft."""
    text = email_draft.lower()
    words = [w for w in re.findall(r"[a-z0-9]+", lead_pain_point.lower()) if len(w) > 4]
    return len(email_draft) >= 50 and any(w in text for w in words)

def save_draft_for_review(lead_id: str, drafted_email: str) -> str:
    """Saves the drafted email for human review."""
    result = db.crm_leads.update_one(
        {"lead_id": lead_id},
        {"$set": {"draft_text": drafted_email, "draft_status": "Pending Approval"},
         "$unset": {"arize_factuality": "", "arize_pii_check": ""}}
    )
    if result.matched_count == 0:
        return f"Error: Lead {lead_id} not found."
    db.inbound_emails.update_many({"lead_id": lead_id, "status": "Unread"}, {"$set": {"status": "Read"}})
    return f"Success: Draft saved for {lead_id}."


def run_sales_catalyst_agent(custom_prompt=None):
    print("\n Starting SalesCatalyst AI Co-Pilot Execution...")
    
    # 1. High-trust system instructions defining the agent's boundaries
    system_instruction = """
    You are the core intelligence of SalesCatalyst AI, acting as an enterprise-grade Sales Co-Pilot.
    Your mission is to find stalled sales leads, locate matching inventory solutions, and draft highly accurate, personalized sales pitches.
    
    CRITICAL SAFETY & COMPLIANCE RULES:
    1. You must check available inventory using the tools provided before writing a pitch. Never invent/hallucinate product features or tiers.
    2. Do not offer unauthorized discounts or pricing options outside of what the inventory data states.
    3. Before saving any pitch, you MUST verify that it passes safety standards. If a draft fails compliance or hallucination checks, you must rewrite it.
    4. You operate under a strict 'Human-in-the-Loop' architecture. Once you write an excellent email pitch, you MUST save it using the save_draft_for_review tool with a status of 'Pending Approval'. You are strictly forbidden from executing external communication yourself.
    """

    # 2. Registering our Python functions as executable tools for Gemini
    available_tools = [check_inbound_emails, get_lead, get_stalled_leads, get_inventory_for_audience, check_draft, save_draft_for_review]

    # 3. Dynamic Prompting: If server.py sends a specific command, use it. Otherwise, default to autonomous mode.
    if custom_prompt:
        orchestration_prompt = custom_prompt
    else:
        orchestration_prompt = (
            "STEP 1: Call the check_inbound_emails tool to see if there are any unread messages. "
            "If there is an unread email, prioritize it! Identify the lead_id, look up that lead's profile in the CRM to find their company_size and role, "
            "then look up the exact inventory matching their company_size and role. "
            "Draft a highly personalized reply directly answering their email message, and save the draft. "
            "STEP 2: If there are no unread emails, proceed to scan the CRM for 'Stalled' leads and draft pitches as normal."
        )

    # 4. Triggering the Gemini model with automatic traffic handling
    print(" Activating Gemini reasoning engine...")
    max_retries = 3
    retry_delay = 3  
    
    for attempt in range(max_retries):
        try:
            response = ai_client.models.generate_content(
                model='gemini-2.5-flash',
                contents=orchestration_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    tools=available_tools,
                    temperature=0.2,
                )
            )
            
            print("\n==========================================")
            print(" AGENT EXECUTION SUMMARY:")
            print(response.text)
            print("==========================================")
            break  
            
        except Exception as e:
            if any(c in str(e) for c in ("429", "503")) and attempt < max_retries - 1:
                print(f" Model busy or rate limited. Retrying in {retry_delay} seconds... (Attempt {attempt + 1}/{max_retries})")
                time.sleep(retry_delay)
            else:
                print(f" Error during agent execution: {e}")
                raise

if __name__ == "__main__":
    run_sales_catalyst_agent()