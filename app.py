import uuid

import ollama
import psycopg
import streamlit as st
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command, interrupt

from tools import check_return


@st.cache_resource
def build_agent(password, demo_order):
    conn = psycopg.connect(host="localhost", port=5433, dbname="retail_agent",
                           user="postgres", password=password, autocommit=True)
    # Stands in for login: the customer who owns the demo order
    email = conn.execute(
        "SELECT c.email FROM orders o JOIN customers c ON c.id = o.customer_id "
        "WHERE o.id = %s", (demo_order,)).fetchone()[0]

    def search_policy(question: str) -> str:
        """Search the shop's return policy."""
        vector = ollama.embed(model="bge-m3", input=question)["embeddings"][0]
        rows = conn.execute(
            "SELECT content FROM policy_chunks ORDER BY embedding <=> %s::vector LIMIT 3",
            (str(list(vector)),)).fetchall()
        return "\n".join(r[0] for r in rows)

    @tool(return_direct=True)
    def request_return(order_id: int, reason: str) -> str:
        """Request a return for the customer's order. The owner must approve it."""
        eligible, message = check_return(conn, email, order_id)
        if not eligible:
            return message
        item_id, quantity = conn.execute(
            "SELECT id, quantity FROM order_items WHERE order_id = %s",
            (order_id,)).fetchone()
        existing = conn.execute(
            "SELECT status FROM return_requests WHERE order_item_id = %s "
            "AND status <> 'rejected'", (item_id,)).fetchone()
        if existing:
            return f"A return for this order already exists. Status: {existing[0]}."
        answer = interrupt(f"Order {order_id}. {message} Reason: {reason}")
        status = "approved" if answer == "y" else "rejected"
        conn.execute(
            "INSERT INTO return_requests (order_item_id, quantity, reason, status, "
            "decided_at, decided_by) VALUES (%s, %s, %s, %s, now(), 'owner')",
            (item_id, quantity, reason, status))
        return f"The owner {status} the return."

    return create_agent(
        ChatOllama(model="qwen3:8b", temperature=0),
        tools=[search_policy, request_return],
        system_prompt="You are a shop support assistant. Only state what the tools return. "
                      "A wrong size chosen by the customer is not a damaged or wrong item.",
        checkpointer=InMemorySaver(),
    )


st.title("Shop Support")
password = st.sidebar.text_input("Database password", type="password")
order_id = int(st.sidebar.number_input("Demo order", min_value=1, value=3))
if not password:
    st.stop()

agent = build_agent(password, order_id)
state = st.session_state
if state.get("order_id") != order_id:
    state.order_id, state.messages, state.pending = order_id, [], None


def run(payload):
    result = agent.invoke(payload, state.config)
    if "__interrupt__" in result:
        state.pending = result["__interrupt__"][0].value
    else:
        state.pending = None
        state.messages.append(("assistant", result["messages"][-1].content))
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