from getpass import getpass

import ollama

from core import MAX_DISTANCE, connect

# (question, text that the correct passage contains)
CASES = [
    ("What is the deadline for sending something back?", "Return window"),
    ("Are socks returnable?", "Non-returnable"),
    ("Should the original packaging be kept?", "Condition:"),
    ("The item came broken. What now?", "Damaged or wrong"),
    ("Who checks my return request?", "Approval:"),
    ("Can a parcel still on the way be returned?", "Orders not yet delivered"),
    ("When is my order dispatched?", "shipped within 2"),
    ("How many days in transit?", "Delivery usually"),
    ("How much is postage?", "Shipping is free"),
    ("Can I call off my order?", "cancelled only before"),
    ("How fast are refunds?", "Refunds are issued"),
    ("Which account receives the refund?", "original payment"),
    ("Can I trade it for a different size?", "Direct exchanges"),
    ("It doesn't fit. Do I pay to post it back?", "For wrong size"),
]

conn = connect(getpass("Database password: "))
first, found, lines = 0, 0, []

for question, expected in CASES:
    vector = str(list(ollama.embed(model="bge-m3", input=question)["embeddings"][0]))
    rows = conn.execute(
        "SELECT content, embedding <=> %s::vector AS distance "
        "FROM policy_chunks ORDER BY distance LIMIT 4", (vector,)).fetchall()
    # Same filter as search_policy in core.py
    limit = min(MAX_DISTANCE, rows[0][1] + 0.1)
    kept = [content for content, distance in rows
            if rows[0][1] < MAX_DISTANCE and distance <= limit]
    rank = next((i for i, c in enumerate(kept, 1) if expected in c), None)
    first += rank == 1
    found += rank is not None
    lines.append(f"{'PASS' if rank else 'FAIL'} rank={rank} "
                 f"best={rows[0][1]:.3f} {question}")

lines.append(f"\nPassed to the model: {found}/{len(CASES)}")
lines.append(f"Ranked first: {first}/{len(CASES)}")
print("\n".join(lines))
with open("retrieval_results.txt", "w", encoding="utf-8") as file:
    file.write("\n".join(lines))