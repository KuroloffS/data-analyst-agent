# Shortcuts. On Windows without `make`, copy the command after the target name.
export PYTHONPATH := src

.PHONY: help install db ask ask-mcp sql mcp app eval eval-mcp eval-ablation test lint format

help:           ## list commands
	@grep -E '^[a-z-]+:.*## ' Makefile | sed 's/:.*## /\t/'

install:        ## install dependencies
	pip install -r requirements-dev.txt

db:             ## build the sample database at data/shop.db
	python -m analyst.sample_db --out data/shop.db

ask:            ## make ask Q="What was revenue in 2025?"
	python -m analyst.cli ask "$(Q)"

ask-mcp:        ## same, but the tools run in the MCP server
	python -m analyst.cli ask "$(Q)" --transport mcp

sql:            ## make sql Q="SELECT COUNT(*) FROM orders"   (no LLM)
	python -m analyst.cli sql "$(Q)"

mcp:            ## run the MCP server on stdio (for MCP clients)
	python -m analyst.mcp_server

app:            ## Streamlit UI at http://localhost:8501
	streamlit run app/streamlit_app.py

eval:           ## 25-task benchmark + 5 attacks (needs an LLM)
	python eval/run_eval.py

eval-mcp:       ## benchmark with tools over MCP
	python eval/run_eval.py --transport mcp

eval-ablation:  ## benchmark without the business glossary
	python eval/run_eval.py --no-glossary

test:           ## offline tests (no LLM, no keys)
	pytest -q

lint:
	ruff check . && ruff format --check .

format:
	ruff format . && ruff check --fix .
