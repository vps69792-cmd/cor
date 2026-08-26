from html import escape

from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def mention(game, user_id):
    player = game.players.get(str(user_id), {})
    name = escape(player.get("name", f"Player {user_id}"))
    return f'<a href="tg://user?id={user_id}">{name}</a>'


def lobby_text(game):
    count = len(game.players)
    return (
        "╭━━━ ⚔️ <b>CORE WAR</b> ━━━╮\n"
        "┃ <b>SHADOW PROTOCOL</b>\n"
        "╰━━━━━━━━━━━━━━━━━━━━╯\n\n"
        "🎮 <b>Game Lobby</b>\n"
        f"👥 Players: <b>{count}/12</b>\n"
        f"👑 Host: {mention(game, game.host_id)}\n\n"
        "Use <b>/join</b> to enter the war.\n"
        "The lobby stays open for <b>60 seconds</b>.\n\n"
        "⚡ <b>6 players</b> → Mode 6\n"
        "🔥 <b>12 players</b> → Mode 12\n\n"
        "Host controls:\n"
        "• /mode6 — lock six active players\n"
        "• /waitfor12 — wait for a full lobby\n"
        "• /startgame — launch the match"
    )


def vote_keyboard(game):
    police_ids = {
        int(uid) for uid, role in game.current_roles.items()
        if role == "Police"
    }

    rows = []
    for uid in game.active_ids:
        if uid in police_ids:
            continue
        player = game.players.get(str(uid), {})
        rows.append([
            InlineKeyboardButton(
                f"🗳️ {player.get('name', 'Unknown')}",
                callback_data=f"police_vote:{uid}",
            )
        ])

    return InlineKeyboardMarkup(rows)


def leaderboard(game):
    ranked = sorted(
        game.active_ids,
        key=lambda uid: game.score(uid),
        reverse=True,
    )

    lines = [
        "╭━━ 🏆 <b>CORE LEADERBOARD</b> ━━╮",
        "╰━━━━━━━━━━━━━━━━━━━━╯",
        "",
    ]

    medals = ["🥇", "🥈", "🥉"]

    for index, uid in enumerate(ranked, 1):
        medal = medals[index - 1] if index <= 3 else f"{index}."
        lines.append(
            f"{medal} {mention(game, uid)}  •  "
            f"<b>{game.score(uid)}</b> core"
        )

    return "\n".join(lines)


def role_dm(role):
    cards = {
        "Police": (
            "╭━━ 👮 <b>YOUR ROLE</b> ━━╮\n"
            "╰━━━━━━━━━━━━━━━━╯\n\n"
            "You are <b>POLICE</b>.\n\n"
            "Your identity is public in the group.\n"
            "During the Police Vote, select one player you suspect is the Thief.\n\n"
            "🎯 Correct guess: <b>+12 core</b>\n"
            "❌ Wrong guess: <b>-8 core</b>\n"
            "⏰ No vote: <b>-8 core</b>\n\n"
            "Your vote becomes locked immediately."
        ),
        "Thief": (
            "🕵️ <b>YOU ARE THE THIEF</b>\n\n"
            "Your identity is secret.\n"
            "Avoid being correctly identified by Police.\n\n"
            "If a Police officer fails to catch you, you gain <b>+8 core</b> "
            "from that failed guess."
        ),
        "Leader": "🎩 <b>YOU ARE THE LEADER</b>\n\nYour identity is secret.\n\nYou gain <b>+10 core</b> every round.",
        "Minister": "👑 <b>YOU ARE THE MINISTER</b>\n\nYour identity is secret.\n\nYou gain <b>+15 core</b> every round.",
        "King": "🤴 <b>YOU ARE THE KING</b>\n\nYour identity is secret.\n\nYou gain <b>+20 core</b> every round.",
        "Queen": "👸 <b>YOU ARE THE QUEEN</b>\n\nYour identity is secret.\n\nYou gain <b>+19 core</b> every round.",
    }
    return cards[role]


def core_card(name, delta, total):
    sign = "+" if delta >= 0 else ""
    return f"• {name}: <b>{sign}{delta}</b> → <b>{total}</b>"
