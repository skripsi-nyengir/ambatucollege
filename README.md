# PlaneBot

Discord bot that monitors Plane work items and sends deadline notifications.

## Features

- **Multi-guild support**: Each Discord server can configure its own Plane project
- **Deadline monitoring**: Checks for upcoming and overdue deadlines at configurable intervals (default: 30 minutes)
- **Rich notifications**: Discord embeds with colors (orange for upcoming, red for overdue)
- **Duplicate prevention**: Tracks sent notifications to avoid spam
- **Slash commands**: Modern Discord slash commands for configuration
- **Timezone support**: Configure timezone per guild for accurate deadline calculation
- **Manual trigger**: `/checknow` command for on-demand deadline checks

## Setup

### 1. Install dependencies

```bash
pip install -e ".[dev]"
```

### 2. Configure environment

Copy the example file and edit with your credentials:

```bash
cp .env.example .env
```

Edit `.env`:
```
DISCORD_TOKEN=your_discord_bot_token_here
PLANE_API_KEY=your_plane_api_key_here
PLANE_API_BASE=https://api.plane.so/api/v1
PLANE_WEB_BASE=https://app.plane.so
DEFAULT_THRESHOLD_HOURS=24
```

**Note**: The Discord token exposed earlier should be revoked and regenerated in the Discord Developer Portal before use.

### 3. Run the bot

```bash
python -m planebot
```

## Docker Setup

### Using Docker Compose (Recommended)

1. Create `.env` file (see above)

2. Build and run:
   ```bash
   docker-compose up -d
   ```

3. View logs:
   ```bash
   docker-compose logs -f
   ```

4. Stop:
   ```bash
   docker-compose down
   ```

### Using Docker directly

```bash
# Build
docker build -t planebot .

# Run
docker run -d \
  --name planebot \
  --env-file .env \
  -v $(pwd)/planebot.db:/app/planebot.db \
  --restart unless-stopped \
  planebot
```

## Discord Setup

1. Create a Discord application at https://discord.com/developers/applications
2. Create a bot user and copy the token
3. Enable "Message Content Intent" in the Bot settings
4. Generate an OAuth2 URL with `bot` and `applications.commands` scopes
5. Add the bot to your server

## Configuration Commands

All commands require "Manage Server" permission.

### `/setchannel #channel`
Set the channel where deadline notifications will be sent.

### `/setproject <workspace_slug> <project_id>`
Set the Plane project to monitor.
- `workspace_slug`: Found in your Plane URL (e.g., `my-team` in `https://app.plane.so/my-team/`)
- `project_id`: The UUID of your Plane project

### `/listprojects <workspace_slug>`
List all projects in a Plane workspace to find the correct project ID.
- `workspace_slug`: Found in your Plane URL

### `/setthreshold <hours>`
Set how many hours before the deadline to warn (1-168 hours).

### `/setcheckinterval <minutes>`
Set how often the bot checks for deadlines (5-1440 minutes, default: 30).

### `/settimezone <timezone>`
Set the timezone for deadline calculations (e.g., `UTC`, `Asia/Jakarta`, `America/New_York`).

### `/checknow`
Manually trigger a deadline check and see results.

## How It Works

1. **Polling**: At the configured interval, the bot fetches all work items from configured Plane projects
2. **Filtering**: Completed and cancelled items are skipped
3. **Deadline Check**: Items with `target_date` are checked against the current time
4. **Notifications**: 
   - **Upcoming**: Items due within the threshold hours (orange embed)
   - **Overdue**: Items past their deadline (red embed)
5. **Deduplication**: Each notification is tracked to prevent duplicate alerts

## Development

### Running tests

```bash
pytest tests/ -v
```

### Project Structure

```
planebot/
├── src/planebot/
│   ├── __init__.py
│   ├── __main__.py          # Entry point
│   ├── bot.py               # Bot class and lifecycle
│   ├── config.py            # Environment configuration
│   ├── logging.py           # Logging setup
│   ├── cogs/
│   │   ├── admin.py         # Slash commands
│   │   └── monitor.py       # Deadline monitoring
│   ├── monitoring/
│   │   └── deadlines.py     # Deadline classification logic
│   ├── plane/
│   │   ├── client.py        # Plane API client
│   │   └── models.py        # Data models
│   └── store/
│       ├── db.py            # Database schema
│       └── repos.py         # Repository classes
├── tests/
│   ├── test_deadline_logic.py
│   ├── test_dedup_repo.py
│   ├── test_plane_client.py
│   └── test_smoke.py
├── pyproject.toml
├── .env.example
├── Dockerfile               # Docker image
├── docker-compose.yml       # Docker Compose config
├── .dockerignore
└── README.md
```

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DISCORD_TOKEN` | Yes | - | Discord bot token |
| `PLANE_API_KEY` | Yes | - | Plane API key |
| `PLANE_API_BASE` | No | `https://api.plane.so/api/v1` | Plane API base URL |
| `PLANE_WEB_BASE` | No | `https://app.plane.so` | Plane web base URL |
| `DEFAULT_THRESHOLD_HOURS` | No | `24` | Default deadline threshold |

## License

MIT
