from getpass import getpass

import ollama
import psycopg


def embed(text):
    return str(list(ollama.embed(model="bge-m3", input=text)["embeddings"][0]))


password = getpass("Database password: ")

with psycopg.connect(host="localhost", port=5433, dbname="retail_agent",
                     user="postgres", password=password) as conn:
    rows = conn.execute("SELECT id, content FROM policy_chunks").fetchall()
    for chunk_id, content in rows:
        conn.execute("UPDATE policy_chunks SET embedding = %s::vector WHERE id = %s",
                     (embed(content), chunk_id))

    results = conn.execute(
        "SELECT content, embedding <=> %s::vector AS distance "
        "FROM policy_chunks ORDER BY distance LIMIT 3",
        (embed("Can I send my shoes back?"),)).fetchall()

for content, distance in results:
    print(round(distance, 3), content)