# PLANEBOT KNOWLEDGE BASE

**Generated:** 2025-04-13  
**Type:** Python Discord Bot  
**Stack:** discord.py, aiohttp, aiosqlite, Plane API

## OVERVIEW
Discord bot that monitors Plane work items and sends deadline notifications to Discord channels. Multi-guild support with per-server configuration.

## STRUCTURE
```
.
├── src/planebot/        # Main package
│   ├── cogs/            # Discord command groups
│   ├── monitoring/      # Deadline tracking logic
│   ├── plane/           # Plane API client
│   └── store/           # SQLite persistence
├── tests/               # pytest test suite
├── data/                # SQLite database
├── pyproject.toml       # Project config + deps
├── Dockerfile           # Container image
└── docker-compose.yml   # Compose setup
```

## WHERE TO LOOK
| Task | Location | Notes |
|------|----------|-------|
| Add commands | `src/planebot/cogs/` | Use `admin.py` for slash commands, `monitor.py` for background tasks |
| Change deadline logic | `src/planebot/monitoring/deadlines.py` | Classification logic for upcoming/overdue |
| Modify Plane API | `src/planebot/plane/client.py` | API client with aiohttp |
| Update models | `src/planebot/plane/models.py` | Pydantic/dataclass models |
| Database changes | `src/planebot/store/` | `db.py` for schema, `repos.py` for queries |
| Bot lifecycle | `src/planebot/bot.py` | PlaneBot class, setup_hook, close |
| Config | `src/planebot/config.py` | Environment variable loading |
| Entry point | `src/planebot/__main__.py` | `python -m planebot` |

## CONVENTIONS
- **Python**: 3.10+, line length 100 (ruff)
- **Imports**: Sorted with ruff (isort rules enabled)
- **Typing**: Use type hints (target: py310)
- **Docstrings**: Google style (pydocstyle convention)
- **Async**: All I/O is async (discord.py, aiohttp, aiosqlite)

## COMMANDS
```bash
# Run bot
python -m planebot

# Tests
pytest tests/ -v

# Lint
ruff check src/ tests/
ruff format src/ tests/

# Docker
docker-compose up -d
docker-compose logs -f
```

## ANTI-PATTERNS
- No GitHub Actions CI/CD (non-standard)
- No Makefile for task automation
- Docker volume mount discrepancy: README shows file mount, compose shows directory mount

## NOTES
- Uses `src/` layout (modern Python)
- Package: `planebot` (import as `from planebot import ...`)
- Pytest: asyncio mode auto, tests in `tests/`, pythonpath includes `src/`
- Ruff rules: E, F, I, W, N, UP, B, C4, SIM (ignores E501)
