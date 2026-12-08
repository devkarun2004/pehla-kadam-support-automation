# Pehla Kadam — WhatsApp Support Inbox Automation

A simple, reproducible Python 3.10+ pipeline that classifies WhatsApp customer support messages (English & Hinglish) into 8 predefined intents, drafts policy-compliant replies for 10 representative messages, enforces programmatic guardrails, and exports Google Sheets-ready `.csv` and `.xlsx` files.

## Architecture
1. **Input Validation:** Loads `support_messages_200.csv` and `reply_policy.txt`, verifying required columns and unique `message_id`s.
2. **Structured Classification:** Calls `gemini-2.5-flash` at `temperature=0.0` with a Pydantic `Literal` schema so invalid labels are rejected at parse time.
3. **Retry Logic:** Exponential backoff for transient API/rate-limit errors.
4. **Policy-Grounded Reply Generation & Guardrails:** Generates 10 replies strictly grounded in `reply_policy.txt` and validates word count (<= 60), zero emojis, and single-line `stop_messages` compliance.
5. **Telemetry & Export:** Logs real API token usage and cost (USD & INR) and writes `support_inbox_results.csv` and `support_inbox_results.xlsx`.

## Setup & Execution
```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure API key (.env)
echo "GEMINI_API_KEY=your_api_key_here" > .env

# 3. Run the pipeline
python workflow.py
```

## Deliverables Included
* `support_inbox_results.csv` & `support_inbox_results.xlsx` — Google Sheets-ready 3-column output (`message_id`, `intent`, `draft_reply`).
* `workflow.py` & `requirements.txt` — Executable local pipeline.
* `prompts.txt` — Exact classification and reply-generation prompts.
* `cost_analysis.md` — 1,000-message cost model (USD & INR).
* `qc_report.md` — Automated QC checks, intent distribution, and ambiguity log.
