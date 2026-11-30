.PHONY: help test lint format install-dev run pyinstaller icons clean

help:
	@echo "Available targets:"
	@echo "  make test         - Run tests with coverage"
	@echo "  make lint         - Run ruff checks"
	@echo "  make format       - Format code with ruff"
	@echo "  make install-dev  - Install in development mode with test dependencies"
	@echo "  make run          - Run the application from source"
	@echo "  make pyinstaller  - Build a standalone executable"
	@echo "  make icons        - Regenerate assets/icon.{png,ico,icns}"
	@echo "  make clean        - Clean build artifacts"

test:
	python -m pytest

lint:
	ruff check .
	ruff format --check .

format:
	ruff format .

install-dev:
	pip install -e ".[dev]"

run:
	PYTHONPATH=src python main.py

icons:
	python tools/generate_icon.py

pyinstaller:
	@case "$$(uname -s)" in \
		Darwin) icon=assets/icon.icns ;; \
		MINGW*|MSYS*|CYGWIN*) icon=assets/icon.ico ;; \
		*) icon=assets/icon.png ;; \
	esac; \
	PYTHONPATH=src pyinstaller --onefile --windowed \
		--icon=$$icon \
		--collect-all=tkinterweb \
		--collect-all=tkinterdnd2 \
		--collect-data=md_viewer \
		--name=MarkdownViewer main.py

clean:
	rm -rf build dist *.spec __pycache__ .pytest_cache .ruff_cache .coverage
	find . -name "*.pyc" -delete
	find . -name "__pycache__" -type d -prune -exec rm -rf {} +
