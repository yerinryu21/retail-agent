import uuid

import streamlit as st
from langgraph.types import Command

from core import build_agent, read_result

get_agent = st.cache_resource(build_agent)

st.title("Shop Support")
password = st.sidebar.text_input("Database password", type="password")
order_id = int(st.sidebar.number_input("Demo order", min_value=1, value=3))
if not password:
    st.stop()

agent = get_agent(password, order_id)
state = st.session_state
if state.get("order_id") != order_id:
    state.order_id, state.messages, state.pending = order_id, [], None


def run(payload):
    state.pending, answer = read_result(agent.invoke(payload, state.config))
    if answer:
        state.messages.append(("assistant", answer))
    st.rerun()


for role, text in state.messages:
    st.chat_message(role).write(text)

if state.pending:
    st.info("Waiting for the shop owner's approval.")
    st.sidebar.subheader("Owner approval")
    st.sidebar.write(state.pending)
    if st.sidebar.button("Approve"):
        run(Command(resume="y"))
    if st.sidebar.button("Reject"):
        run(Command(resume="n"))

if text := st.chat_input("How can we help?", disabled=bool(state.pending)):
    state.messages.append(("user", text))
    state.config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    run({"messages": [{"role": "user", "content": text}]})