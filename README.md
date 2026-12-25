# Shop Support Agent

An AI agent for handling return requests in a small online shop. Eligibility is decided by code, and every eligible return requires approval from the shop owner.

## Features

- Return-policy search with embeddings (bge-m3 and pgvector)
- LangGraph agent with tool calling, running a local model (qwen3:8b through Ollama)
- Owner approval before a return is saved
- Order access limited to the customer who owns the order
- Streamlit chat page with an owner approval panel

## Tested cases

### Demo

<img width="1568" height="716" alt="image" src="https://github.com/user-attachments/assets/b5c56f3b-b80c-4f0b-8dc0-0c9daeee36f7" />


| Case | Result |
|---|---|
| Eligible item | Owner approval requested, then saved |
| Non-returnable item | Refused, nothing saved |
| Repeat request | Existing return reported |
| Order of another customer | Reported as not found |
| Policy question | Answered from the policy |

## A problem found during testing

The model reported a return request as submitted after the tool had refused it. The return tool now sends its result directly to the customer, so the model cannot reword the decision.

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

## Limitations

- Sample data only
- Demo order selector in place of a real login
- No conversation memory between messages
- Single-item orders only
- Runs locally
