# DataSafe DB - Development Commands
# Cross-platform commands for macOS, Windows, and Linux

# Show available commands
default:
    @just --list

# Install dependencies and sync environment
install:
    uv sync

# Run the full test suite
test:
    uv run pytest

# Run tests with coverage
test-cov:
    uv run pytest --cov=src --cov-report=term-missing --cov-report=html

# Run specific test by name
test-match pattern:
    uv run pytest -k "{{pattern}}"

# Format code with ruff
format:
    uv run ruff format

# Lint code with ruff
lint:
    uv run ruff check

# Fix linting issues automatically
fix:
    uv run ruff check --fix

# Run type checking with mypy
typecheck:
    uv run mypy src

# Run all quality checks (lint, typecheck, format check)
check:
    uv run ruff check
    uv run ruff format --check
    uv run mypy src

# Clean build artifacts and cache
clean:
    rm -rf build/
    rm -rf dist/
    rm -rf .pytest_cache/
    rm -rf htmlcov/
    rm -rf .coverage
    rm -rf .mypy_cache/
    rm -rf .ruff_cache/
    find . -type d -name "__pycache__" -exec rm -rf {} +
    find . -type f -name "*.pyc" -delete

# Build the package
build:
    uv build

# Run example script
example script="basic":
    uv run python examples/{{script}}.py

# Start development shell
shell:
    uv run python

# Show project info
info:
    @echo "DataSafe DB - Secure data processing with DuckDB encryption"
    @echo "Python version: $(uv run python --version)"
    @echo "UV version: $(uv --version)"
    @echo "Project location: $(pwd)"

# Set up pre-commit hooks (if using pre-commit)
setup-hooks:
    uv run pre-commit install

# Generate coverage report and open in browser (macOS/Linux)
coverage: test-cov
    #!/usr/bin/env sh
    if command -v open >/dev/null 2>&1; then
        open htmlcov/index.html
    elif command -v xdg-open >/dev/null 2>&1; then
        xdg-open htmlcov/index.html
    else
        echo "Coverage report generated in htmlcov/index.html"
    fi