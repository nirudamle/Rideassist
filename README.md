# RideWise Assist
## Run (Python 3.10+)
1. `pip install -r requirements.txt`
2. Put `ridewise.db` and the five policy PDFs in `data/`.
3. Copy `.env.example` to `.env` and set the NeoStats key and model (URL only if one is given).
4. `streamlit run app.py`

## Architecture
    Streamlit (role, customer_id)
      -> access.py: in-memory, role-scoped, read-only copy of the DB (IST)
      -> assistant.py: LLM with all policies in the prompt, tool loop
           -> tools.py: booking_details, quote, run_sql
           -> fees.py: deterministic money rules
