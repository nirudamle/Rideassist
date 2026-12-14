import os
import streamlit as st
from dotenv import load_dotenv
from openai import OpenAI, OpenAIError
from access import scoped_db
from auth import verify
from assistant import ROOT, answer

load_dotenv()
st.set_page_config(page_title="RideWise Assist", page_icon="🛵")
st.title("🛵 RideWise Assist")
st.caption("Bookings, charges, refunds and rental policies")

def start(role, cid):
    try:
        db = scoped_db(str(ROOT / "data" / "ridewise.db"), role, cid)
    except ValueError as e:
        st.error(str(e)); return
    st.session_state.update(user=(role, cid), db=db, history=[], shown=[])
    st.rerun()

def login():
    if os.environ.get("AUTH_ENABLED", "").lower() == "true":
        name = st.text_input("Username").strip().upper()
        password = st.text_input("Password", type="password")
        if st.button("Log in"):
            role = verify(name, password)
            if role:
                start(role, name if role == "customer" else None)
            else:
                st.error("Login failed. After 5 wrong tries, wait 5 minutes.")
        return
    # Evaluation mode: role and ID are chosen, as the brief requires
    role = st.radio("Sign in as", ["Customer", "Support agent"]).split()[-1].lower()
    cid = st.text_input("Customer ID", placeholder="CUST0001").strip().upper() if role == "customer" else None
    if st.button("Log in"):
        if role == "customer" and not cid:
            st.error("Enter your customer ID.")
        else:
            start(role, cid)

if "user" not in st.session_state:
    login()
    st.stop()

role, cid = st.session_state.user
st.sidebar.write(f"Signed in as **{cid or 'Support agent'}**")
if st.sidebar.button("New conversation"):
    st.session_state.update(history=[], shown=[])
if st.sidebar.button("Log out"):
    st.session_state.clear()
    st.rerun()

def show(role_, text, evidence):
    with st.chat_message(role_, avatar="🧑" if role_ == "user" else "🛵"):
        st.markdown(text.replace("$", "\\$"))
        if evidence:
            with st.expander(f"🔍 How this was answered ({len(evidence)} step(s))"):
                for e in evidence:
                    st.markdown(f"**{e['tool'].replace('_', ' ').title()}** " +
                                ", ".join(f"`{v}`" for v in e["input"].values()))
                    st.json(e["result"], expanded=False)

for item in st.session_state.shown:
    show(*item)

examples = (["What is my latest booking?", "What is the cancellation policy?", "What if I return an EV with low battery?"]
            if role == "customer" else
            ["What was charged on B-0002?", "How many vehicles are in maintenance?", "What is the late return fee?"])
clicked = None
if not st.session_state.shown:
    for col, example in zip(st.columns(3), examples):
        if col.button(example, use_container_width=True):
            clicked = example

typed = st.chat_input("Ask about bookings, charges or policies", max_chars=1500)
if question := typed or clicked:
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