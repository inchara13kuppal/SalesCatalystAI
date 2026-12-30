import os
import hmac
from flask import Flask, jsonify, request
from flask_cors import CORS
from pymongo import MongoClient
from dotenv import load_dotenv

# Import your modular tools
from agent import run_sales_catalyst_agent 

load_dotenv()
MONGO_URI = os.getenv("MONGO_URI")

app = Flask(__name__)
CORS(app) 

client = MongoClient(MONGO_URI)
db = client.salescatalyst

def is_owner():
    """True only if the request carries the ADMIN_TOKEN set on the host."""
    token = os.getenv("ADMIN_TOKEN")
    sent = request.headers.get("X-Admin-Token", "")
    return bool(token) and hmac.compare_digest(sent.encode(), token.encode())

@app.route('/api/health', methods=['GET'])
def health():
    """Touches the database, so a scheduled ping also counts as Atlas activity."""
    try:
        client.admin.command('ping')
        return jsonify({"status": "ok"}), 200
    except Exception as e:
        print(f"Health check failed: {e}")
        return jsonify({"status": "db_unreachable"}), 503

# The source CSV has blank company names; hide those rows and never draft for them
HAS_COMPANY = {"company": {"$nin": ["Unknown", "", None]}}

@app.route('/api/leads', methods=['GET'])
def get_leads():
    """Endpoint for the frontend to fetch and display all leads."""
    try:
        # Leads that already have a draft come first, so visitors see samples
        leads = list(db.crm_leads.find({**HAS_COMPANY, "draft_text": {"$exists": True}}, {"_id": 0}).limit(20))
        leads += list(db.crm_leads.find({**HAS_COMPANY, "draft_text": {"$exists": False}}, {"_id": 0}).limit(20 - len(leads) or 1))
        hidden = [row.get("lead_id") for row in db.crm_leads.find(
            {"company": {"$in": ["Unknown", "", None]}}, {"_id": 0, "lead_id": 1})]
        return jsonify({"status": "success", "data": leads, "hidden_missing_company": hidden}), 200
    except Exception as e:
        print(f"Request failed: {e}")  # details stay in the server log
        return jsonify({"status": "error", "message": "Something went wrong. Check the server logs."}), 500

@app.route('/api/run-agent', methods=['POST'])
def trigger_agent():
    """Triggers the AI Agent to process un-drafted Kaggle leads."""
    if not is_owner():
        return jsonify({"status": "error", "message": "Only the owner can run the agent."}), 401
    try:
        print(" Waking up AI Co-Pilot...")
        
        # 1. Find 1 lead to process (Limiting to 1 prevents the UI from timing out)
        pending_leads = list(db.crm_leads.find({**HAS_COMPANY, "draft_status": "Not Started", "status": {"$in": ["Stalled", "Cold"]}}).limit(1))
        
        if not pending_leads:
            return jsonify({"status": "success", "logs": "No new leads require attention."}), 200

        # 2. Command the agent for this specific Kaggle lead
        for lead in pending_leads:
            lead_id = lead['lead_id']
            company = lead['company']
            pain_point = lead['pain_point']
            
            print(f"Commanding Agent to process {company} ({lead_id})...")
            
            # The dynamic prompt that connects your data to the AI
            prompt = f"""
            You are an expert Enterprise SDR. 
            Look up the lead with ID '{lead_id}' at the company '{company}'.
            Their primary pain point is: "{pain_point}".
            Call `get_lead`, then `get_inventory_for_audience`, then `check_inbound_emails` with this lead_id to see if there are any unread messages from this lead.
            Draft a highly personalized sales email addressing their pain point and replying to any inbound messages.
            You MUST use the `save_draft_for_review` tool to save the final draft.
            """
            
            # TRIGGERING THE AI
            run_sales_catalyst_agent(custom_prompt=prompt)

            saved = db.crm_leads.find_one({"lead_id": lead_id, "draft_status": "Pending Approval"})
            if not saved:
                return jsonify({"status": "error", "message": "Agent finished without saving a draft."}), 502
            
        return jsonify({"status": "success", "logs": "Agent successfully processed the lead."}), 200
        
    except Exception as e:
        print(f"Request failed: {e}")  # details stay in the server log
        return jsonify({"status": "error", "message": "Something went wrong. Check the server logs."}), 500

@app.route('/api/approve/<lead_id>', methods=['POST'])
def approve_lead(lead_id):
    """Saves the owner's edited draft and marks it approved. Nothing is emailed."""
    if not is_owner():
        return jsonify({"status": "error", "message": "Only the owner can approve."}), 401
    try:
        lead = db.crm_leads.find_one({"lead_id": lead_id})
        if not lead:
            return jsonify({"status": "error", "message": "Lead not found."}), 404
        data = request.get_json(silent=True) or {}
        final_text = data.get("draft_text") or lead.get("draft_text")
        if not final_text:
            return jsonify({"status": "error", "message": "No draft to approve."}), 400
        db.crm_leads.update_one(
            {"lead_id": lead_id},
            {"$set": {"draft_text": final_text, "draft_status": "Approved"}}
        )
        return jsonify({"status": "success", "message": f"Lead {lead_id} approved."}), 200
    except Exception as e:
        print(f"Request failed: {e}")  # details stay in the server log
        return jsonify({"status": "error", "message": "Something went wrong. Check the server logs."}), 500

if __name__ == '__main__':
    print(" Starting SalesCatalyst API Server on http://localhost:5000...")
    app.run(debug=False, port=5000)