# tg_bot_crm2 — AI-Powered Telegram CRM Bot

A modular Telegram bot that classifies and routes conversations using an LLM backend. Built with `aiogram`, it supports dynamic module loading, Stripe payments, Google Sheets integration, and structured logging.

## Features

- LLM-based conversation classification and routing
- Pluggable module architecture (add new intents without touching core)
- Stripe payment integration
- Google Sheets logging
- Docker support
- Structured logging with `structlog`

## Tech Stack

Python 3.10+ · aiogram · pydantic · httpx · Stripe API · Google Sheets API · Docker

## Getting Started

```bash
cp .env.example .env
# fill in your tokens
docker compose up --build
```

## Project Structure

```
├── bot.py                 # Entry point
├── core/                  # Engine, config, types, module loader
├── llm/                   # LLM client abstraction
├── modules/               # Conversation modules (intents)
├── integrations/          # Stripe, Google Sheets clients
├── tests/
└── docker-compose.yml
```

## License

MIT
