# Atlas Copilot

## Overview

Atlas Copilot is an enterprise support and knowledge copilot designed to ingest support tickets and documents, answer user questions with citations, and eventually perform actions through a team of AI agents.

This project is developed as part of the 20-day Python to Agentic AI program.

## Day 1 - Project Setup

Day 1 focuses on establishing a reproducible Python development environment and creating the initial project structure.

### Technology Stack

- Python
- uv - Python package and environment management
- Ruff - Linting and formatting
- pytest - Automated testing
- Git - Version control

### Project Structure

```text
Atlas Copilot/
├──.venv
├── src/
│   └── atlas/
│       ├── api/
│       ├── ingestion/
│       ├── models/
│       ├── agents/
│       ├── core/
│       ├── cli.py
│       └── __init__.py
├── tests/
├── requirements.txt
├── pyproject.toml
├── uv.lock
├── .python-version
├── .gitignore
├── requirement.txt
└── README.md
```

## Prerequisites

- Python 3.12 or higher
- uv
- Git
- Visual Studio Code (recommended)

## Installation

Clone the repository:

```bash
git clone <repository-url>
```

Navigate to the project directory:

```bash
cd "Atlas Copilot"
```

Install uv if it is not already installed:

```bash
py -m pip install uv
```

Create and synchronize the virtual environment:

```bash
uv sync --dev
```

Alternatively, install dependencies using pip:

```bash
pip install -r requirements.txt
```

## Run the Application

Check the application version:

```bash
uv run atlas --version
```

Display help:

```bash
uv run atlas --help
```

## Run Tests

```bash
uv run pytest
```

## Code Quality

Check Python code using Ruff:

```bash
uv run ruff check .
```

Format Python code:

```bash
uv run ruff format .
```

## Architecture

The initial architecture is intentionally a placeholder.

Future development will introduce:

- API layer
- Document and ticket ingestion
- Domain models
- AI agent orchestration
- Business services
- Knowledge retrieval and citations
- React frontend integration


## License

For educational and project development purposes.