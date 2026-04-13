# PLANEBOT PACKAGE

**Path:** `src/planebot/`  
**Role:** Main Discord bot package

## STRUCTURE
```
planebot/
├── __init__.py          # Package version
├── __main__.py          # Entry point: python -m planebot
├── bot.py               # PlaneBot class (discord.Bot)
├── config.py            # Environment config (pydantic-settings)
├── logging.py           # Structured logging setup
├── cogs/                # Discord.py command cogs
│   ├── admin.py         # /setchannel, /setproject, etc.
│   └── monitor.py       # Background deadline monitoring
├── monitoring/          # Deadline logic
│   └── deadlines.py     # Classify work items (upcoming/overdue)
├── plane/               # Plane.so API
│   ├── client.py        # aiohttp API client
│   └── models.py        # Data models
└── store/               # SQLite persistence
    ├── db.py            # Schema + migrations
    └── repos.py         # Repository pattern
```

## COG PATTERN
Discord.py cogs are loaded in `bot.py:setup_hook()`:
```python
await self.load_extension("planebot.cogs.monitor")
await self.load_extension("planebot.cogs.admin")
```

## WHERE TO LOOK
| Task | Location |
|------|----------|
| New slash command | `cogs/admin.py` |
| Background task | `cogs/monitor.py` |
| Deadline classification | `monitoring/deadlines.py` |
| API request/response | `plane/client.py`, `plane/models.py` |
| DB query | `store/repos.py` |
| Schema change | `store/db.py` |

## NOTES
- Bot uses `discord.ext.commands.Bot` subclass
- Intents: default only (no privileged intents required)
- Session: `aiohttp.ClientSession` created in `setup_hook()`
- Cleanup: `close()` closes session before super().close()
