# Shop Support Agent

A customer support agent for a small online shop. It answers policy questions with retrieval-augmented generation (RAG) and handles return requests, with eligibility decided by code and every eligible return approved by the shop owner.

## Features

- Policy search with embeddings and pgvector, with sources shown
- Handover to the shop owner when no relevant policy is found
- LangGraph agent with tool calling and owner approval
- MCP server for return eligibility checks and saving decisions
- Order access limited to the customer who owns the order
- Streamlit chat page with an owner approval panel

## Demo

<img width="1568" height="716" alt="image" src="https://github.com/user-attachments/assets/b5c56f3b-b80c-4f0b-8dc0-0c9daeee36f7" /

![alt text](image.png)

![alt text](image-1.png)

## Architecture

```mermaid
flowchart TD
    A[Customer message] --> B[LangGraph agent: qwen3:8b]
    B -->|Policy question| C[Policy search: bge-m3 and pgvector]
    C --> D[Answer with sources, or handover]
    B -->|Return request| E[MCP server: eligibility check]
    E -->|Not eligible| F[Reason sent to customer]
    E -->|Eligible| G[Owner approval]
    G --> H[MCP server: decision saved]
```

The agent's code calls the MCP server. The model never supplies the customer's email.

## Evaluation

| Test | Checks | Result |
|---|---|---|
| Retrieval (14 questions) | Correct passage reaches the model | 14/14, 12 ranked first |
| Development set (33 questions) | Policy, off-topic, returns, prompt injection | 33/33 |
| Holdout (15 questions) | New wording | 11/15 first run, 14/15 after fixes |

The development set and the holdout questions were used to make fixes, so the later scores are not unseen results. Checks are keyword-based, and results can vary between runs.

## Problems found through testing

- A refused return was reported as submitted. The return tool's result is now sent directly to the customer.
- Return requests without a reason were not checked. The instructions were updated.
- The model searched with vague wording. Search now uses the customer's own message.
- The model sometimes skipped the search. The search is now enforced in code.

## Setup

Requirements: Docker, Ollama and Python.

```
docker run --name retail-db -e POSTGRES_PASSWORD=<password> -e POSTGRES_DB=retail_agent -p 5433:5432 -d pgvector/pgvector:pg17
pip install -r requirements.txt
ollama pull bge-m3
ollama pull qwen3:8b
```

Run `setup.sql` against the `retail_agent` database, then:

```
python embed.py
streamlit run app.py
```

Tests: `python eval_retrieval.py`, `python evals.py` and `python evals.py holdout`.

## Known issues and limitations

- One question about swapping a hoodie has taken over 30 minutes. The cause is unknown.
- A question about a two-week-old order can wrongly be told that the return period has closed.
- Sample data only, with a demo order selector in place of a login.
- No conversation memory, single-item orders only, and local use only.