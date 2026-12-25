from getpass import getpass

import ollama

from core import connect

conn = connect(getpass("Database password: "))

for question in ["How many days do I have to return an item?",
                 "Can I send my shoes back?"]:
    print("\n" + question)
    vector = str(list(ollama.embed(model="bge-m3", input=question)["embeddings"][0]))
    rows = conn.execute(
        "SELECT c.content, c.embedding <=> %s::vector AS distance "
        "FROM policy_chunks c ORDER BY distance LIMIT 8", (vector,)).fetchall()
    for rank, (content, distance) in enumerate(rows, 1):
        print(f"  {rank}. {distance:.3f} {content[:60]}")