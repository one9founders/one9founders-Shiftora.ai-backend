# Shiftora.ai Backend

Enterprise AI Automation Platform Backend API

## Overview

Shiftora.ai is an enterprise AI automation platform that helps businesses automate repetitive tasks using AI agents. This repository contains the backend API built with FastAPI.

## Features

- **Multi-tenant Architecture**: Organizations with user management
- **AI Agent Framework**: Extensible agent system for automation tasks
- **Integration Hub**: Connect to CRM, email, communication tools
- **Workflow Engine**: Create custom automation workflows
- **LLM Abstraction**: Support for OpenAI and Anthropic models
- **Vector Memory**: Semantic search using Qdrant
- **Background Tasks**: Celery for async job processing
- **Billing**: Stripe integration for subscriptions

## Tech Stack

- **Framework**: FastAPI
- **Database**: PostgreSQL with asyncpg
- **Cache/Queue**: Redis
- **Vector DB**: Qdrant
- **Task Queue**: Celery
- **LLM**: OpenAI, Anthropic
- **Auth**: JWT + OAuth2

## Getting Started

### Prerequisites

- Python 3.11+
- PostgreSQL 15+
- Redis 7+
- Qdrant (optional, for vector search)

### Installation

1. Clone the repository:
```bash
git clone https://github.com/one9founders/one9founders-Shiftora.ai-backend.git
cd one9founders-Shiftora.ai-backend
```

2. Install dependencies:
```bash
poetry install
```

3. Copy environment variables:
```bash
cp .env.example .env
```

4. Run database migrations:
```bash
poetry run alembic upgrade head
```

5. Start the development server:
```bash
poetry run fastapi dev app/main.py
```

### Docker

Run with Docker Compose:
```bash
docker-compose up -d
```

## API Documentation

Once running, access the API docs at:
- Swagger UI: http://localhost:8000/api/docs
- ReDoc: http://localhost:8000/api/redoc

## Project Structure

```
app/
├── api/v1/          # API endpoints
├── agents/          # AI agent implementations
├── core/            # Core utilities (security, database)
├── integrations/    # Third-party integrations
├── llm/             # LLM providers and memory
├── models/          # SQLAlchemy models
├── schemas/         # Pydantic schemas
├── services/        # Business logic
├── workers/         # Celery tasks
└── main.py          # FastAPI application
```

## Available Agents

- **SDR Agent**: Automated sales outreach
- **Inbox Zero Agent**: Email management and categorization
- **CRM Hygiene Agent**: CRM data cleanup and enrichment

## License

Proprietary - All rights reserved
