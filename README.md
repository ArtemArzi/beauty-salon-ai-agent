# 🤖 Beauty Salon AI Agent

> AI-powered booking assistant for beauty salons using LangGraph, YClients API, and Telegram

[![Python](https://img.shields.io/badge/Python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)](https://fastapi.tiangolo.com/)
[![LangChain](https://img.shields.io/badge/LangChain-0.1+-orange.svg)](https://langchain.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## 📋 Overview

An intelligent AI agent that automates booking appointments for beauty salons through Telegram. Built with LangGraph for multi-agent orchestration, integrated with YClients API for real-time availability checking and booking management.

### ✨ Key Features

- 🗣️ **Natural Language Understanding**: Understands human-friendly date/time expressions ("завтра в 14:00", "в пятницу вечером")
- 🔄 **Multi-Agent Workflow**: Supervisor → Wizard → SlotHunter → Speaker architecture
- 📅 **Real-time Availability**: Direct integration with YClients API
- 🏢 **Multi-tenant Support**: Supports multiple salons with separate configurations
- 📊 **LangSmith Observability**: Full tracing and debugging capabilities
- 🚀 **Production Ready**: FastAPI backend with async/await, structured logging

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Telegram Bot                           │
└─────────────────────┬───────────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────────┐
│                   FastAPI Webhook                           │
│  ┌───────────────────────────────────────────────────────┐ │
│  │                 LangGraph Workflow                     │ │
│  │                                                         │ │
│  │  Supervisor ──▶ Wizard ──▶ SlotHunter ──▶ Speaker     │ │
│  │      │            │            │             │         │ │
│  │      │            │            │             │         │ │
│  │   Routes      Extracts    Checks        Generates     │ │
│  │   tasks       booking     YClients      response      │ │
│  │               details     API                          │ │
│  └───────────────────────────────────────────────────────┘ │
└─────────────────────┬───────────────────────────────────────┘
                      │
        ┌─────────────┼─────────────┐
        │             │             │
        ▼             ▼             ▼
   Supabase      YClients      LangSmith
   (Context)      (Bookings)    (Observability)
```

### Agent Workflow

1. **Supervisor**: Routes messages to appropriate agents
2. **Wizard**: Extracts booking details (service, staff, date, time)
3. **SlotHunter**: Checks availability via YClients API
4. **Speaker**: Generates natural language responses

---

## 🚀 Quick Start

### Prerequisites

- Python 3.12+
- OpenAI API key
- Telegram Bot Token
- YClients account with API access
- Supabase project (for multi-tenant context)

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/beauty-salon-ai-agent.git
cd beauty-salon-ai-agent

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt
```

### Configuration

1. Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```

2. Fill in your credentials in `.env`:
```bash
# OpenAI
OPENAI_API_KEY=sk-proj-...

# Telegram
TELEGRAM_BOT_TOKEN=123456:ABC-DEF...
TELEGRAM_WEBHOOK_SECRET=your-secret

# YClients
YCLIENTS_PARTNER_TOKEN=your-partner-token

# Supabase
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_KEY=your-anon-key

# LangSmith (optional, for debugging)
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=lsv2_pt_...
LANGCHAIN_PROJECT=beauty-salon-bot
```

### Run Locally

```bash
# Start the server
uvicorn app.main:app --reload --port 8000
```

### Set Up Telegram Webhook

```bash
# Make the script executable
chmod +x set_webhook.sh

# Set webhook (requires ngrok or public URL)
./set_webhook.sh https://your-domain.com/webhook
```

---

## 📁 Project Structure

```
agent_b2c2/
├── app/
│   ├── core/              # Configuration and logging
│   │   ├── config.py
│   │   └── logging.py
│   ├── db/                # Database layers
│   │   ├── buffer.py      # SQLite message buffer
│   │   └── supabase.py    # Multi-tenant context
│   ├── graph/             # LangGraph workflow
│   │   ├── nodes/         # Agent nodes
│   │   │   ├── supervisor.py
│   │   │   ├── wizard.py
│   │   │   ├── slot_hunter.py
│   │   │   └── speaker.py
│   │   ├── builder.py     # Graph builder
│   │   └── workflow.py    # Compiled graph
│   ├── services/          # External APIs
│   │   ├── telegram.py
│   │   └── yclients.py
│   ├── state/             # State schemas
│   │   └── schema.py
│   ├── utils/             # Utilities
│   │   └── datetime_parser.py
│   └── main.py            # FastAPI entry point
├── background/            # Background jobs
│   └── guardian.py        # YClients webhook handler
├── docs/                  # Documentation
│   └── LANGSMITH_SETUP.md
├── tests/                 # Tests
├── .env.example           # Environment template
├── requirements.txt       # Python dependencies
└── README.md              # This file
```

---

## 🧪 Testing

### Run Tests

```bash
pytest
```

### Test LangSmith Integration

```bash
python simple_langsmith_test.py
```

### Manual Testing (without Telegram)

```bash
curl -X POST http://localhost:8000/webhook \
  -H 'Content-Type: application/json' \
  -d '{
    "message": {
      "message_id": 1,
      "from": {"id": 123, "first_name": "Test"},
      "chat": {"id": 123, "type": "private"},
      "text": "Хочу записаться на стрижку завтра в 15:00"
    }
  }'
```

---

## 🔍 Observability & Debugging

This project uses **LangSmith** for tracing and debugging.

### Setup LangSmith

1. Sign up at https://smith.langchain.com/
2. Get your API key
3. Add to `.env`:
   ```bash
   LANGCHAIN_TRACING_V2=true
   LANGCHAIN_API_KEY=lsv2_pt_...
   LANGCHAIN_PROJECT=beauty-salon-bot
   ```

### What You'll See

- 📊 Visual traces of all agent workflows
- ⏱️ Latency for each step (Wizard, SlotHunter, Speaker)
- 💰 Token usage and cost per request
- ❌ Error traces with full stack traces
- 🔄 Time-travel debugging (rollback state and retry)

See [docs/LANGSMITH_SETUP.md](docs/LANGSMITH_SETUP.md) for details.

---

## 🛠️ Key Technologies

- **[LangGraph](https://github.com/langchain-ai/langgraph)**: Multi-agent workflow orchestration
- **[LangChain](https://github.com/langchain-ai/langchain)**: LLM framework
- **[FastAPI](https://fastapi.tiangolo.com/)**: Modern async web framework
- **[OpenAI GPT-4o-mini](https://platform.openai.com/)**: Natural language understanding
- **[YClients API](https://yclients.com/)**: Beauty salon management
- **[Supabase](https://supabase.com/)**: Multi-tenant database
- **[LangSmith](https://smith.langchain.com/)**: Observability and tracing
- **[Structlog](https://www.structlog.org/)**: Structured logging

---

## 📖 How It Works

### Example Conversation

```
User: Привет! Хочу записаться на маникюр завтра в 14:00

Bot: Записываю вас на маникюр. К какому мастеру хотите записаться?

User: К Анне

Bot: Отлично! Записываю вас на маникюр к Анне на 20 ноября в 14:00. Подтверждаете?

User: Да

Bot: ✅ Вы записаны на маникюр к Анне на 20 ноября в 14:00! Ждём вас! 😊
```

### Behind the Scenes

1. **Wizard** extracts: `{service: "маникюр", date: "завтра", time: "14:00"}`
2. **DateTime Parser** normalizes: `{date: "2025-11-20", time: "14:00"}`
3. **SlotHunter** calls YClients API to check availability
4. **SlotHunter** creates booking when user confirms
5. **Speaker** generates friendly response

---

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## 🙏 Acknowledgments

- Built with ❤️ using LangChain and LangGraph
- Inspired by modern conversational AI patterns
- Thanks to the open-source community

---

## 📞 Support

For questions or issues, please open a GitHub issue or contact [your-email@example.com](mailto:your-email@example.com).

---

**Made with 🤖 AI assistance**
