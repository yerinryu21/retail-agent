import re

import ollama
import psycopg
import uuid

from langchain.agents.middleware import after_model
from langchain_core.messages import AIMessage
from langchain.agents import create_agent
from langchain.tools import ToolRuntime, tool
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt

from tools import check_return

MAX_DISTANCE = 0.5
HANDOVER = "I couldn't find this in our policies, so please contact the shop owner."

@after_model
def force_search(state, runtime):
    """If the model answers without using any tool, search the policy anyway."""
    last = state["messages"][-1]
    if not last.tool_calls and not any(m.type == "tool" for m in state["messages"]):
        call = {"name": "search_policy", "args": {}, "id": str(uuid.uuid4())}
        return {"messages": [AIMessage(content="", tool_calls=[call], id=last.id)]}
    

def connect(password):
    return psycopg.connect(host="localhost", port=5433, dbname="retail_agent",
                           user="postgres", password=password, autocommit=True)


def build_agent(password, demo_order):
    conn = connect(password)
    # Stands in for login: the customer who owns the demo order
    email = conn.execute(
        "SELECT c.email FROM orders o JOIN customers c ON c.id = o.customer_id "
        "WHERE o.id = %s", (demo_order,)).fetchone()[0]

    @tool
    def search_policy(runtime: ToolRuntime) -> str:
        """Search the shop's return, shipping and refund policies for the customer's question."""
        question = next(m.content for m in reversed(runtime.state["messages"])
                        if m.type == "human")
        vector = str(list(ollama.embed(model="bge-m3", input=question)["embeddings"][0]))
        rows = conn.execute(
            "SELECT d.title, c.content, c.embedding <=> %s::vector AS distance "
            "FROM policy_chunks c JOIN policy_documents d ON d.id = c.document_id "
            "ORDER BY distance LIMIT 4", (vector,)).fetchall()
        if not rows or rows[0][2] >= MAX_DISTANCE:
            return "NO_POLICY_FOUND"
        limit = min(MAX_DISTANCE, rows[0][2] + 0.1)
        return "\n".join(f"[{t}] {c}" for t, c, d in rows if d <= limit)

    @tool(return_direct=True)
    def request_return(order_id: int, reason: str = "not given") -> str:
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
        ChatOllama(model="qwen3:8b", temperature=0, num_predict=2048,
                   client_kwargs={"timeout": 120}),
        tools=[search_policy, request_return],
        middleware=[force_search],
        system_prompt="You are a shop support assistant. Always use a tool before answering. "
                      "Answer in one to three short sentences using only facts written in the "
                      "tool results. Do not add up or calculate times or prices. "
                      "Do not add notes, assumptions or advice. "
                      "When a customer asks to return an order, call request_return at once, "
                      "even if no reason is given. "
                      "A wrong size chosen by the customer is not a damaged or wrong item.",
        checkpointer=InMemorySaver(),
    )


def read_result(result):
    """Returns (approval question, None) or (None, reply to the customer)."""
    if "__interrupt__" in result:
        return result["__interrupt__"][0].value, None
    tools = [m for m in result["messages"] if m.type == "tool"]
    answer = result["messages"][-1].content
    if not any(m.name == "request_return" for m in tools):
        found = "\n".join(m.content for m in tools)
        titles = sorted(set(re.findall(r"^\[(.+?)\]", found, re.M)))
        answer = (f"{answer}\n\nSources: {', '.join(titles)}"
                  if titles and answer.strip() else HANDOVER)
    return None, answer