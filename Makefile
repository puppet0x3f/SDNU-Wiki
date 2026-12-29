PYTHON ?= python3
RAG_PY := .venv-rag/bin/python
CASE ?= udp
GROUP ?= reader
SECTION ?= all
FEED := .venv/bin/python scripts/feed.py
PREVIEW := work/feed-preview

.PHONY: rag-bootstrap rag-doctor rag-test rag-build-local rag-smoke rag-dev rag-e2e rag-replay sync-live rag-sync-live
rag-bootstrap:
	$(PYTHON) -m venv .venv-rag
	$(RAG_PY) -m pip install --disable-pip-version-check -r requirements-rag.lock
	npm ci --prefer-offline --no-audit --no-fund

rag-doctor:
	$(RAG_PY) -m rag.cli doctor

rag-test:
	node --experimental-strip-types tests_e2e/clock.mjs
	$(RAG_PY) -m unittest discover -s tests_rag -v

sync-live rag-sync-live:
	$(RAG_PY) -m rag.cli sync-live

rag-replay:
	$(RAG_PY) -m rag.cli replay --case $(CASE)

rag-build-local: rag-doctor
	$(RAG_PY) -m rag.cli build-local

rag-smoke:
	$(RAG_PY) -m rag.cli smoke --case $(CASE)

rag-dev: rag-build-local
	node scripts/rag-dev.mjs

rag-e2e: rag-doctor
	node tests_e2e/$(GROUP).mjs $(GROUP)

.PHONY: feed-scan feed-preview
feed-preview: FEED_ARGS := --work $(PREVIEW)/private --public $(PREVIEW)/data
feed-scan feed-preview:
	@if [ "$@" = feed-preview ] && [ ! -d "$(PREVIEW)/data" ]; then \
		mkdir -p "$(PREVIEW)" && cp -R public/data "$(PREVIEW)/data"; \
	fi
ifeq ($(SECTION),all)
	$(FEED) scan --section courses
endif
	$(FEED) scan --section $(SECTION) $(FEED_ARGS)
