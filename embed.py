from getpass import getpass

import ollama
import psycopg

QUESTIONS = [
    "Can I send my shoes back?",
    "How long does delivery take?",
    "Who pays return shipping if I picked the wrong size?",
    "Do you sell laptops?",
    "What is the capital of France?",
]


def embed(text):
    return str(list(ollama.embed(model="bge-m3", input=text)["embeddings"][0]))


password = getpass("Database password: ")

with psycopg.connect(host="localhost", port=5433, dbname="retail_agent",
                     user="postgres", password=password) as conn:
    rows = conn.execute(
        "SELECT c.id, d.title, c.content FROM policy_chunks c "
        "JOIN policy_documents d ON d.id = c.document_id").fetchall()
    for chunk_id, title, content in rows:
        conn.execute("UPDATE policy_chunks SET embedding = %s::vector WHERE id = %s",
                     (embed(f"{title}. {content}"), chunk_id))
    print("Passages embedded:", len(rows))

    for question in QUESTIONS:
        print("\n" + question)
        for title, content, distance in conn.execute(
                "SELECT d.title, c.content, c.embedding <=> %s::vector AS distance "
                "FROM policy_chunks c JOIN policy_documents d ON d.id = c.document_id "
                "ORDER BY distance LIMIT 4", (embed(question),)):
            print(f"  {distance:.3f} [{title}] {content[:60]}")