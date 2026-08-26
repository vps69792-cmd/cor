# ⚔️ CORE WAR: SHADOW PROTOCOL

Premium English Telegram social-deduction party game.

## Stack

- Python 3.10+
- python-telegram-bot 22.8
- SQLite persistence
- Async JobQueue timers
- Inline callback voting

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env`:

```env
BOT_TOKEN=YOUR_TELEGRAM_BOT_TOKEN
DATABASE_PATH=core_war.sqlite3
```

Run:

```bash
python main.py
```

## Important Telegram setup

Players must open the bot privately and press `/start` before the bot can DM their secret role.

Add the bot to the Telegram group and give it permission to send messages.

## Commands

- `/newgame` — create lobby
- `/join` — join lobby
- `/mode6` — six active players
- `/waitfor12` — wait for twelve
- `/startgame` — launch
- `/mycore` — current core
- `/score` — current score
- `/leaderboard` — ranking
- `/status` — current game state
- `/cancelgame` — host cancellation

## Game modes

Mode 6:
- 1 Thief
- 1 Police
- 1 Leader
- 1 Minister
- 1 King
- 1 Queen

Mode 12:
- 2 of every role
- all 12 players active
- no bench

## Role rotation

Every active player receives each of the six roles exactly once per six-round cycle.

Mode 12 additionally attempts to avoid repeating the same role partner from the immediately previous round.

## Scoring

- King: +20
- Queen: +19
- Minister: +15
- Leader: +10
- Police correct: +12
- Police wrong: -8
- Police timeout: -8
- Thief escaped from a failed police guess: +8

The first player to reach 100+ core triggers the winner check. If multiple players cross 100 in the same round, the highest score wins; exact ties are joint winners.

## Production note

For multi-instance hosting, replace the SQLite state layer with PostgreSQL/Redis and add distributed job locking.
