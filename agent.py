from getpass import getpass

import ollama
import psycopg
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command, interrupt

from tools import check_return

ORDER_ID = 3
conn = psycopg.connect(host="localhost", port=5433, dbname="retail_agent",
                       user="postgres", password=getpass("Database password: "),
                       autocommit=True)
# Stands in for a logged-in customer; the model cannot change it
EMAIL = conn.execute(
    "SELECT c.email FROM orders o JOIN customers c ON c.id = o.customer_id "
    "WHERE o.id = %s", (ORDER_ID,)).fetchone()[0]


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
    eligible, message = check_return(conn, EMAIL, order_id)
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

    answer = interrupt(f"Approve return for order {order_id}? {message} Reason: {reason}")
    status = "approved" if answer == "y" else "rejected"
    conn.execute(
        "INSERT INTO return_requests (order_item_id, quantity, reason, status, "
        "decided_at, decided_by) VALUES (%s, %s, %s, %s, now(), 'owner')",
        (item_id, quantity, reason, status))
    return f"The owner {status} the return."


agent = create_agent(
    ChatOllama(model="qwen3:8b", temperature=0),
    tools=[search_policy, request_return],
    system_prompt="You are a shop support assistant. Only state what the tools return. "
                  "A wrong size chosen by the customer is not a damaged or wrong item. "
                  "Do not promise shipping costs, refunds or next steps that no tool stated.",
    checkpointer=InMemorySaver(),
)
config = {"configurable": {"thread_id": "demo"}}
message = f"I want to return order {ORDER_ID}. It's the wrong size."
result = agent.invoke({"messages": [{"role": "user", "content": message}]}, config)

while "__interrupt__" in result:
    print(result["__interrupt__"][0].value)
    result = agent.invoke(Command(resume=input("Owner, approve? (y/n): ")), config)

for m in result["messages"]:
    for call in getattr(m, "tool_calls", []):
        print("TOOL:", call["name"], call["args"])

print(result["messages"][-1].content)