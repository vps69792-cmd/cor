import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
DATABASE_PATH = os.getenv("DATABASE_PATH", "core_war.sqlite3")
JOIN_SECONDS = int(os.getenv("JOIN_SECONDS", "60"))
VOTE_SECONDS = int(os.getenv("VOTE_SECONDS", "30"))
NEXT_ROUND_DELAY = int(os.getenv("NEXT_ROUND_DELAY", "3"))

MIN_PLAYERS = 6
MAX_PLAYERS = 12

ROLE_THIEF = "Thief"
ROLE_POLICE = "Police"
ROLE_LEADER = "Leader"
ROLE_MINISTER = "Minister"
ROLE_KING = "King"
ROLE_QUEEN = "Queen"

ROLES = [ROLE_THIEF, ROLE_POLICE, ROLE_LEADER, ROLE_MINISTER, ROLE_KING, ROLE_QUEEN]

ROLE_ICON = {
    ROLE_THIEF: "🕵️",
    ROLE_POLICE: "👮",
    ROLE_LEADER: "🎩",
    ROLE_MINISTER: "👑",
    ROLE_KING: "🤴",
    ROLE_QUEEN: "👸",
}

FIXED_CORE = {
    ROLE_KING: 20,
    ROLE_QUEEN: 19,
    ROLE_MINISTER: 15,
    ROLE_LEADER: 10,
}

POLICE_CORRECT = 12
POLICE_WRONG = -8
THIEF_ESCAPE = 8
WIN_CORE = 100

def validate_config():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is missing. Put it in .env.")
