import os
import streamlit as st
from dotenv import load_dotenv
from openai import OpenAI, OpenAIError
from access import scoped_db
from assistant import ROOT, answer

load_dotenv()
st.title("RideWise Assist")

role = st.sidebar.radio("Role", ["Customer", "Support agent"]).split()[-1].lower()
cid = st.sidebar.text_input("Customer ID", placeholder="CUST0001").strip().upper() if role == "customer" else None
new = st.sidebar.button("New conversation")
if role == "customer" and not cid:
    st.info("Enter a customer ID to start."); st.stop()

session = (role, cid)
if new or st.session_state.get("session") != session:
    try:
        db = scoped_db(str(ROOT / "data" / "ridewise.db"), role, cid)
    except ValueError as e:
        st.error(str(e)); st.stop()
    st.session_state.update(session=session, db=db, history=[], shown=[])

def show(role_, text, evidence):
    with st.chat_message(role_):
        st.markdown(text.replace("$", "\\$"))
        if evidence:
            with st.expander("How this was answered"):
                st.json(evidence, expanded=False)

for item in st.session_state.shown:
    show(*item)

if question := st.chat_input("Ask about bookings, charges or policies", max_chars=1500):
    show("user", question, None)
    history = st.session_state.history
    size = len(history)
    history.append({"role": "user", "content": question})
    try:
        client = OpenAI(base_url=os.environ.get("LLM_BASE_URL") or None, api_key=os.environ["LLM_API_KEY"],
                        timeout=40, max_retries=3)
        with st.spinner("Checking..."):
            text, evidence = answer(client, st.session_state.db, role, cid, history)
    except KeyError as e:
        del history[size:]; st.error(f"Missing setting {e} in .env"); st.stop()
    except OpenAIError as e:
        del history[size:]; st.error(f"The AI service is unavailable ({type(e).__name__}). Please try again."); st.stop()
    st.session_state.shown += [("user", question, None), ("assistant", text, evidence)]
    show("assistant", text, evidence)
