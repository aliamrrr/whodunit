IBEX_FOLDER := third_party/ibex
IBEX_URL := https://github.com/lowRISC/ibex
IBEX_COMMIT := 222e3759f545a109ba1eb72b6e2b38591fa26606

PYTHON := $(or $(wildcard .venv/bin/python),python3)
WHODUNIT := PYTHONPATH=src $(PYTHON) -m whodunit
N ?= 1
COUNT ?= 50
ROUNDS ?= 10
USD ?= 2

.PHONY: help setup install board check cases demo serve case eval climb final blackbox stats phoenix dev test lint audit clean

help:
	@echo "First time     make setup, make install, make check"
	@echo "The page       make serve"
	@echo "The agents     make case N=7, make eval COUNT=10, make stats"
	@echo "The prompts    make climb ROUNDS=10 USD=2, make final, make blackbox"
	@echo "The faults     make cases, make demo"
	@echo "The traces     make phoenix"
	@echo "The quality    make dev, make test, make lint, make audit"

setup:
	test -d $(IBEX_FOLDER) || (git init -q $(IBEX_FOLDER) \
	  && git -C $(IBEX_FOLDER) fetch -q --depth 1 $(IBEX_URL) $(IBEX_COMMIT) \
	  && git -C $(IBEX_FOLDER) checkout -q FETCH_HEAD)
	$(MAKE) board

install:
	test -d .venv || python3 -m venv .venv
	.venv/bin/pip install -q --require-hashes -r requirements.lock
	test -f .env || install -m 600 .env.example .env

board:
	$(WHODUNIT) board

check: board
	$(WHODUNIT) check

cases: board
	$(WHODUNIT) cases

demo:
	$(WHODUNIT) export

serve:
	$(WHODUNIT) serve

case:
	$(WHODUNIT) case $(N)

eval:
	$(WHODUNIT) eval $(COUNT)

climb:
	$(WHODUNIT) climb $(ROUNDS) $(USD)

final:
	$(WHODUNIT) final

blackbox:
	WHODUNIT_CHIP_ACCESS=blackbox $(WHODUNIT) climb $(ROUNDS) $(USD)
	WHODUNIT_CHIP_ACCESS=blackbox $(WHODUNIT) final

stats:
	$(WHODUNIT) stats

phoenix:
	test -d .venv-phoenix || (python3 -m venv .venv-phoenix && .venv-phoenix/bin/pip install -q -r requirements-phoenix.in)
	PHOENIX_WORKING_DIR=$(CURDIR)/.phoenix PHOENIX_HOST=127.0.0.1 PHOENIX_TELEMETRY_ENABLED=false .venv-phoenix/bin/phoenix serve

dev:
	.venv/bin/pip install -q -r requirements-dev.in

test:
	$(PYTHON) -m pytest

lint:
	$(PYTHON) -m ruff check src tests
	$(PYTHON) -m ruff format --check src tests
	$(PYTHON) -m mypy
	$(PYTHON) -m bandit -q -c pyproject.toml -r src

audit:
	$(PYTHON) -m pip_audit --require-hashes -r requirements.lock

clean:
	rm -rf build
