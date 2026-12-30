# SalesCatalyst AI

A human-in-the-loop sales agent. It looks up a lead, matches a product from your inventory, drafts an outreach email, evaluates the draft, and waits for a person to approve it. It never sends email.

**Live demo:** https://salescatalystai-web.vercel.app (view and copy drafts; running the agent is owner-only)

**Skill on Agensi:** https://www.agensi.io/skills/b2b-outreach-drafter

## Screenshots

### Lead list
Drafted leads appear first, with a notice for leads hidden because data is missing.

<img src="docs/leads.png" alt="Lead list with missing-data notice" width="800">

### Draft that passed evaluation
Each draft shows its factuality result, leak checks and the judge's reasoning.

<img src="docs/passed.png" alt="Draft that passed evaluation" width="800">

### Draft flagged by the checks
An unfilled placeholder is caught and the draft is marked for review.

<img src="docs/flagged.png" alt="Draft flagged for an unfilled placeholder" width="800">

### Phone layout

<img src="docs/phone.png" alt="Lead list on a phone" width="300">

## How it works

1. **Agent:** Gemini (`gemini-3.5-flash-lite` by default) with function calling. It reaches MongoDB only through a small set of Python tools.
2. **Evaluation:** every new draft goes through
   - an Arize Phoenix LLM-as-a-judge factuality check against the lead and product data
   - rule checks for internal IDs, product codes, email addresses, phone numbers and unfilled placeholders
3. **Rewrite or flag:** a failed draft gets up to two rewrites, then is shown as flagged. If the judge cannot run, the draft is marked "not evaluated".
4. **Human review:** the owner edits, approves and copies the draft.

Stack: Python, Flask, React, MongoDB Atlas, Vercel.

## Evaluation results

On 10 hand-written test drafts, the judge plus rule checks classified 10/10 correctly and caught 7/7 bad ones ([eval_results.json](eval_results.json)). This is a small test set written alongside the checker, so it is not a general accuracy claim. Run it with `python run_evals.py`.

## Limitations

- The checks reduce mistakes but cannot catch all of them. Review every draft.
- The leak checks are pattern based, not full PII detection.
- Evaluation scores the generated draft, not the owner's later edits.
- Replies from leads are read only while drafting for a new lead; there is no live inbox connection.
- Phoenix is used for evaluation only; tracing is not set up.
- Lead data comes from a Kaggle CRM sales pipeline CSV. Job titles, pain points and company sizes were randomly generated for the demo.

## Run locally

```bash
git clone https://github.com/inchara13kuppal/SalesCatalystAI.git
cd SalesCatalystAI
pip install -r requirements.txt
```

Create `.env` (never commit it):

```
MONGO_URI=your_connection_string
GEMINI_API_KEY=your_key
ADMIN_TOKEN=a_long_random_string
```

```bash
python server.py
# in a second terminal
cd frontend
npm install
```

Create `frontend/.env.local` containing `VITE_API_URL=http://localhost:5000`, run `npm run dev`, and add `?owner` to the URL to see owner controls.

`seed_db.py` and `ingest_kaggle.py` **delete existing collections** before loading data. Use them on a new database only.

## Background

Developed for the Google and Kaggle Agents Intensive Capstone ([write-up](https://www.kaggle.com/competitions/agents-intensive-capstone-project/writeups/Sales-Performance-Optimization-Agent), which describes the original version).
