.PHONY: index ask gate test eval serve

index:  ## read, chunk and embed the corpus, then record its version
	python -m react_docs_rag.index.ingest
	python -m react_docs_rag.index.chunking
	python -m react_docs_rag.index.embed
	python -m react_docs_rag.index.freshness snapshot

ask:  ## make ask Q="How do I clean up an effect?"
	python -m react_docs_rag.pipeline.run "$(Q)"

gate:  ## compare retrieval with the stored baseline, as CI does
	python -m evals.retrieval_gate --canaries

test:
	python -m pytest -q

eval:  ## make eval NAME=my_change   (needs Ollama)
	python -m evals.suite --name "$(NAME)"

serve:
	uvicorn react_docs_rag.service.app:app --env-file .env
