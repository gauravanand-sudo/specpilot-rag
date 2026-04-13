# SpecPilot RAG

SpecPilot RAG is a real retrieval-augmented generation demo for technical documentation. It is built to answer long engineering questions with evidence-backed responses instead of generic chat output.

## Stack

- lexical retrieval over chunked technical docs
- `PyTorch` cross-encoder reranking via Hugging Face sequence-classification models
- `Transformers` text generation for grounded answers
- `FastAPI` web app and JSON API

## What it does

1. Loads technical markdown documents from `knowledge_base/`
2. Splits them into retrieval-sized chunks
3. Runs lexical retrieval to find candidate evidence chunks
4. Reranks the best candidates with a PyTorch cross-encoder
5. Sends only the strongest evidence into the LLM answer prompt
6. Returns the answer together with citations and retrieval trace

## Run locally

```bash
python3 -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open `http://127.0.0.1:8000`.

## API

`POST /api/ask`

```json
{
  "query": "Which sequence enables low-power mode without breaking the wake-up interrupt path?"
}
```

Response includes:

- `answer`
- `citations`
- `retrieval`

## Notes

This project is intentionally small enough to understand end to end, but the pipeline is real:

- retrieval is real
- reranking is real
- generation is real
- citations are tied to retrieved chunks

The sample knowledge base is a compact engineering corpus so the whole system stays explainable during demos and interviews.
