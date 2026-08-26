import asyncio
import random
import time

from telegram import Update
from telegram.constants import ChatType
from telegram.error import BadRequest, Forbidden
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
)

from config import (
    BOT_TOKEN,
    DATABASE_PATH,
    JOIN_SECONDS,
    MAX_PLAYERS,
    MIN_PLAYERS,
    ROLE_POLICE,
    VOTE_SECONDS,
    validate_config,
)
from game_logic import calculate_round, apply_deltas, find_winners
from models import GameState
from rotation import (
    generate_roles,
    update_history,
    update_previous_partners,
)
from state_manager import StateManager
from ui import leaderboard, lobby_text, mention, role_dm, vote_keyboard


class CoreWarBot:
    def __init__(self):
        self.state = StateManager(DATABASE_PATH)

    async def game(self, chat_id):
        return await self.state.load(chat_id)

    @staticmethod
    def group(update):
        return update.effective_chat.type in (
            ChatType.GROUP,
            ChatType.SUPERGROUP,
        )

    async def host_only(self, update, game):
        if update.effective_user.id != game.host_id:
            await update.effective_message.reply_text(
                "🔒 <b>Host only.</b>",
                parse_mode="HTML",
            )
            return False
        return True

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.effective_message.reply_text(
            "⚔️ <b>CORE WAR: SHADOW PROTOCOL</b>\n\n"
            "A premium social deduction game for Telegram.\n\n"
            "Create a lobby in a group with /newgame.",
            parse_mode="HTML",
        )

    async def newgame(self, update, context):
        if not self.group(update):
            await update.effective_message.reply_text(
                "Please create the game inside a Telegram group."
            )
            return

        chat_id = update.effective_chat.id
        user = update.effective_user
        old = await self.game(chat_id)

        if old and old.status in {
            "joining", "running", "voting", "round_result", "paused"
        }:
            await update.effective_message.reply_text(
                "⚠️ A game is already active in this group."
            )
            return

        game = GameState(chat_id=chat_id, host_id=user.id)
        game.players[str(user.id)] = {
            "user_id": user.id,
            "name": user.full_name,
            "username": user.username,
        }
        game.scores[str(user.id)] = 0
        game.rotation_history[str(user.id)] = []
        game.previous_role_partners[str(user.id)] = []
        game.join_deadline = time.time() + JOIN_SECONDS

        await self.state.save(game)

        await update.effective_message.reply_text(
            lobby_text(game),
            parse_mode="HTML",
        )

        context.job_queue.run_once(
            self.join_timeout,
            JOIN_SECONDS,
            data={"chat_id": chat_id},
            chat_id=chat_id,
        )

    async def join(self, update, context):
        if not self.group(update):
            return

        game = await self.game(update.effective_chat.id)
        user = update.effective_user

        if not game or game.status != "joining":
            await update.effective_message.reply_text(
                "❌ There is no open lobby."
            )
            return

        if time.time() > (game.join_deadline or 0):
            await update.effective_message.reply_text(
                "⏰ The lobby timer has expired."
            )
            return

        if str(user.id) in game.players:
            await update.effective_message.reply_text(
                "ℹ️ You are already in the lobby."
            )
            return

        if len(game.players) >= MAX_PLAYERS:
            await update.effective_message.reply_text(
                "🚫 Lobby full — maximum 12 players."
            )
            return

        game.players[str(user.id)] = {
            "user_id": user.id,
            "name": user.full_name,
            "username": user.username,
        }
        game.scores.setdefault(str(user.id), 0)
        game.rotation_history.setdefault(str(user.id), [])
        game.previous_role_partners.setdefault(str(user.id), [])

        await self.state.save(game)

        await update.effective_message.reply_text(
            f"✅ {mention(game, user.id)} joined the lobby.\n"
            f"👥 <b>{len(game.players)}/12</b> players",
            parse_mode="HTML",
        )

        if len(game.players) == MAX_PLAYERS:
            await update.effective_message.reply_text(
                "🔥 <b>FULL LOBBY!</b>\nHost can launch with /startgame.",
                parse_mode="HTML",
            )

    async def join_timeout(self, context):
        chat_id = context.job.data["chat_id"]
        game = await self.game(chat_id)

        if not game or game.status != "joining":
            return

        if len(game.players) < MIN_PLAYERS:
            game.status = game.phase = "cancelled"
            await self.state.save(game)
            await context.bot.send_message(
                chat_id,
                "❌ <b>Lobby closed.</b>\nNot enough players — minimum is 6.",
                parse_mode="HTML",
            )
        else:
            await context.bot.send_message(
                chat_id,
                "⏰ <b>Lobby timer ended.</b>\n\n"
                "Host: choose /mode6, /waitfor12, or /startgame.",
                parse_mode="HTML",
            )

    async def mode6(self, update, context):
        if not self.group(update):
            return

        game = await self.game(update.effective_chat.id)
        if not game:
            await update.effective_message.reply_text(
                "❌ No active game."
            )
            return

        if not await self.host_only(update, game):
            return

        if len(game.players) < MIN_PLAYERS:
            await update.effective_message.reply_text(
                "❌ Mode 6 requires at least 6 players."
            )
            return

        ids = [int(uid) for uid in game.players]
        random.shuffle(ids)

        game.mode = 6
        game.active_ids = ids[:6]
        game.bench = ids[6:]

        await self.state.save(game)

        active = "\n".join(
            f"• {mention(game, uid)}" for uid in game.active_ids
        )
        bench = "\n".join(
            f"• {mention(game, uid)}" for uid in game.bench
        )

        text = (
            "🎮 <b>MODE 6 LOCKED</b>\n\n"
            "🟢 <b>Active Players</b>\n"
            f"{active}\n"
        )

        if bench:
            text += f"\n🪑 <b>Bench</b>\n{bench}\n"

        text += "\n⚡ Host: /startgame"
        await update.effective_message.reply_text(
            text,
            parse_mode="HTML",
        )

    async def waitfor12(self, update, context):
        if not self.group(update):
            return

        game = await self.game(update.effective_chat.id)
        if not game:
            await update.effective_message.reply_text(
                "❌ No active game."
            )
            return

        if not await self.host_only(update, game):
            return

        if len(game.players) >= 12:
            game.mode = 12
            game.active_ids = [int(uid) for uid in game.players]
            await self.state.save(game)
            await update.effective_message.reply_text(
                "🔥 <b>MODE 12 READY!</b>\nHost: /startgame",
                parse_mode="HTML",
            )
        else:
            game.mode = None
            await self.state.save(game)
            await update.effective_message.reply_text(
                f"⏳ Waiting for a full lobby: "
                f"<b>{len(game.players)}/12</b>.",
                parse_mode="HTML",
            )

    async def startgame(self, update, context):
        if not self.group(update):
            return

        game = await self.game(update.effective_chat.id)
        if not game:
            await update.effective_message.reply_text(
                "❌ Create a lobby first with /newgame."
            )
            return

        if not await self.host_only(update, game):
            return

        count = len(game.players)

        if count < MIN_PLAYERS:
            await update.effective_message.reply_text(
                "❌ Game cannot start. Minimum 6 players required."
            )
            return

        if count == 12:
            game.mode = 12
            game.active_ids = [int(uid) for uid in game.players]
            game.bench = []
        elif count == 6:
            game.mode = 6
            game.active_ids = [int(uid) for uid in game.players]
            game.bench = []
        elif game.mode == 6:
            pass
        elif game.mode == 12:
            await update.effective_message.reply_text(
                "❌ Mode 12 requires exactly 12 active players."
            )
            return
        else:
            await update.effective_message.reply_text(
                "Choose /mode6 or /waitfor12 first."
            )
            return

        game.status = "running"
        await self.state.save(game)

        await update.effective_message.reply_text(
            f"⚔️ <b>SHADOW PROTOCOL ACTIVATED</b>\n"
            f"Mode: <b>{game.mode}</b>\n\n"
            "Roles are being assigned...",
            parse_mode="HTML",
        )

        await self.start_round(context, game.chat_id)

    async def start_round(self, context, chat_id):
        game = await self.game(chat_id)
        if not game or len(game.active_ids) < MIN_PLAYERS:
            return

        game.current_round += 1

        roles = generate_roles(
            game.active_ids,
            game.mode,
            game.rotation_history,
            game.previous_role_partners,
        )

        game.current_roles = roles
        game.police_votes = {}

        for uid, role in roles.items():
            if role == ROLE_POLICE:
                game.police_votes[str(uid)] = None

        update_history(game.rotation_history, roles)
        update_previous_partners(game.previous_role_partners, roles)

        game.phase = "police_vote"
        game.status = "voting"
        game.vote_deadline = time.time() + VOTE_SECONDS

        await self.state.save(game)
        await self.send_role_dms(context, game)

        police_ids = [
            int(uid)
            for uid, role in roles.items()
            if role == ROLE_POLICE
        ]

        police_names = ", ".join(
            mention(game, uid) for uid in police_ids
        )

        await context.bot.send_message(
            chat_id,
            "╭━━ 🚨 <b>POLICE REVEAL</b> ━━╮\n"
            "╰━━━━━━━━━━━━━━━━━━━━╯\n\n"
            f"👮 Police: {police_names}\n\n"
            "The Police identity is public.\n"
            "Only Police can submit a vote.",
            parse_mode="HTML",
        )

        await context.bot.send_message(
            chat_id,
            "╭━━ 🗳️ <b>POLICE VOTE</b> ━━╮\n"
            "╰━━━━━━━━━━━━━━━━━━━━╯\n\n"
            "Choose the player you believe is a <b>THIEF</b>.\n\n"
            f"⏳ Time limit: <b>{VOTE_SECONDS}s</b>\n"
            "🔒 Your vote locks instantly.\n"
            "👁️ Every Police vote is public.",
            parse_mode="HTML",
            reply_markup=__import__("ui").vote_keyboard(game),
        )

        context.job_queue.run_once(
            self.vote_timeout,
            VOTE_SECONDS,
            data={"chat_id": chat_id, "round": game.current_round},
            chat_id=chat_id,
        )

    async def send_role_dms(self, context, game):
        for uid in game.active_ids:
            role = game.current_roles.get(str(uid))
            try:
                await context.bot.send_message(
                    uid,
                    role_dm(role),
                    parse_mode="HTML",
                )
            except (Forbidden, BadRequest):
                await context.bot.send_message(
                    game.chat_id,
                    f"⚠️ {mention(game, uid)} could not receive a private role message.\n"
                    "Please open the bot privately and send /start.",
                    parse_mode="HTML",
                )

    async def police_vote(self, update, context):
        query = update.callback_query
        game = await self.game(query.message.chat.id)

        if not game:
            await query.answer("No active game.", show_alert=True)
            return

        voter = query.from_user.id

        if game.current_roles.get(str(voter)) != ROLE_POLICE:
            await query.answer(
                "🚫 You are not Police.",
                show_alert=True,
            )
            return

        if game.phase != "police_vote":
            await query.answer(
                "⏰ Voting phase has ended.",
                show_alert=True,
            )
            return

        if game.police_votes.get(str(voter)) is not None:
            await query.answer(
                "🔒 Your vote is already locked.",
                show_alert=True,
            )
            return

        target = int(query.data.split(":")[1])
        police_ids = [
            int(uid)
            for uid, role in game.current_roles.items()
            if role == ROLE_POLICE
        ]

        if target in police_ids or target not in game.active_ids:
            await query.answer(
                "❌ Invalid target.",
                show_alert=True,
            )
            return

        game.police_votes[str(voter)] = target
        await self.state.save(game)

        await query.answer("✅ Vote locked.")

        await context.bot.send_message(
            game.chat_id,
            f"👮 {mention(game, voter)} suspects "
            f"{mention(game, target)}.",
            parse_mode="HTML",
        )

        if all(
            game.police_votes.get(str(uid)) is not None
            for uid in police_ids
        ):
            await self.finish_voting(context, game)

    async def vote_timeout(self, context):
        data = context.job.data
        game = await self.game(data["chat_id"])

        if (
            not game
            or game.current_round != data["round"]
            or game.phase != "police_vote"
        ):
            return

        police_ids = [
            int(uid)
            for uid, role in game.current_roles.items()
            if role == ROLE_POLICE
        ]

        missing = [
            uid for uid in police_ids
            if game.police_votes.get(str(uid)) is None
        ]

        if missing:
            names = ", ".join(
                mention(game, uid) for uid in missing
            )
            await context.bot.send_message(
                game.chat_id,
                f"⏰ <b>TIMEOUT</b>\n\n"
                f"{names} did not vote.\n"
                "Their result will count as a wrong guess.",
                parse_mode="HTML",
            )

        await self.finish_voting(context, game)

    async def finish_voting(self, context, game):
        if game.phase != "police_vote":
            return

        game.phase = "round_result"
        game.status = "round_result"

        deltas, results, thieves, police = calculate_round(
            game.current_roles,
            game.police_votes,
        )
        apply_deltas(game.scores, deltas)

        await self.state.save(game)

        lines = [
            f"╭━━ 📊 <b>ROUND {game.current_round} RESULT</b> ━━╮",
            "╰━━━━━━━━━━━━━━━━━━━━╯",
            "",
            "🕵️ <b>THIEF:</b> " + ", ".join(
                mention(game, uid) for uid in thieves
            ),
            "",
            "👮 <b>POLICE RESULTS</b>",
        ]

        for police_id in police:
            target = game.police_votes.get(str(police_id))
            result = results[police_id]

            if result == "timeout":
                lines.append(
                    f"• {mention(game, police_id)} — ⏰ Timeout → <b>-8</b>"
                )
            elif result == "correct":
                lines.append(
                    f"• {mention(game, police_id)} → "
                    f"{mention(game, target)} — ✅ <b>+12</b>"
                )
            else:
                lines.append(
                    f"• {mention(game, police_id)} → "
                    f"{mention(game, target)} — ❌ <b>-8</b>"
                )

        lines += ["", "💠 <b>CORE CHANGES</b>"]

        for uid in game.active_ids:
            delta = deltas.get(uid, 0)
            sign = "+" if delta >= 0 else ""
            lines.append(
                f"• {mention(game, uid)}: "
                f"<b>{sign}{delta}</b> → "
                f"<b>{game.score(uid)}</b>"
            )

        await context.bot.send_message(
            game.chat_id,
            "\n".join(lines),
            parse_mode="HTML",
        )

        winners = find_winners(game.scores, game.active_ids)

        if winners:
            await self.finish_game(context, game, winners)
            return

        await asyncio.sleep(3)
        await self.start_round(context, game.chat_id)

    async def finish_game(self, context, game, winners):
        game.status = "finished"
        game.phase = "finished"
        game.winner_ids = winners
        await self.state.save(game)

        if len(winners) == 1:
            title = "🏆 <b>VICTORY</b>"
        else:
            title = "🏆 <b>JOINT VICTORY</b>"

        winner_lines = "\n".join(
            f"👑 {mention(game, uid)} — "
            f"<b>{game.score(uid)} core</b>"
            for uid in winners
        )

        await context.bot.send_message(
            game.chat_id,
            "╭━━ 🏆 <b>GAME OVER</b> ━━╮\n"
            "╰━━━━━━━━━━━━━━━━━━━━╯\n\n"
            f"{title}\n\n"
            f"{winner_lines}\n\n"
            f"{leaderboard(game)}",
            parse_mode="HTML",
        )

    async def mycore(self, update, context):
        if not self.group(update):
            return

        game = await self.game(update.effective_chat.id)
        if not game:
            await update.effective_message.reply_text(
                "❌ No active game."
            )
            return

        uid = update.effective_user.id

        await update.effective_message.reply_text(
            "💠 <b>YOUR CORE</b>\n\n"
            f"⚡ {game.score(uid)} core",
            parse_mode="HTML",
        )

    async def score(self, update, context):
        await self.mycore(update, context)

    async def leaderboard_cmd(self, update, context):
        if not self.group(update):
            return

        game = await self.game(update.effective_chat.id)
        if game:
            await update.effective_message.reply_text(
                leaderboard(game),
                parse_mode="HTML",
            )

    async def status(self, update, context):
        if not self.group(update):
            return

        game = await self.game(update.effective_chat.id)

        if not game:
            await update.effective_message.reply_text(
                "No active game."
            )
            return

        await update.effective_message.reply_text(
            "🎮 <b>GAME STATUS</b>\n\n"
            f"Mode: <b>{game.mode or 'Not selected'}</b>\n"
            f"Players: <b>{len(game.players)}/12</b>\n"
            f"Active: <b>{len(game.active_ids)}</b>\n"
            f"Round: <b>{game.current_round}</b>\n"
            f"Phase: <b>{game.phase}</b>",
            parse_mode="HTML",
        )

    async def cancelgame(self, update, context):
        if not self.group(update):
            return

        game = await self.game(update.effective_chat.id)

        if not game:
            await update.effective_message.reply_text(
                "No active game."
            )
            return

        if not await self.host_only(update, game):
            return

        game.status = "cancelled"
        game.phase = "cancelled"
        await self.state.save(game)

        await update.effective_message.reply_text(
            "🛑 <b>GAME CANCELLED</b>\n\n"
            "The current Shadow Protocol session has been terminated.",
            parse_mode="HTML",
        )

    async def error(self, update, context):
        print("BOT ERROR:", repr(context.error))


def build_app():
    validate_config()

    bot = CoreWarBot()

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    app.add_handler(CommandHandler("start", bot.start))
    app.add_handler(CommandHandler("newgame", bot.newgame))
    app.add_handler(CommandHandler("join", bot.join))
    app.add_handler(CommandHandler("mode6", bot.mode6))
    app.add_handler(CommandHandler("waitfor12", bot.waitfor12))
    app.add_handler(CommandHandler("startgame", bot.startgame))
    app.add_handler(CommandHandler("mycore", bot.mycore))
    app.add_handler(CommandHandler("score", bot.score))
    app.add_handler(CommandHandler("leaderboard", bot.leaderboard_cmd))
    app.add_handler(CommandHandler("status", bot.status))
    app.add_handler(CommandHandler("cancelgame", bot.cancelgame))

    app.add_handler(
        CallbackQueryHandler(
            bot.police_vote,
            pattern=r"^police_vote:\d+$",
        )
    )

    app.add_error_handler(bot.error)

    return app


async def post_init(application):
    from telegram import BotCommand

    await application.bot.set_my_commands([
        BotCommand("start", "Open Core War"),
        BotCommand("newgame", "Create a new lobby"),
        BotCommand("join", "Join the lobby"),
        BotCommand("mode6", "Select Mode 6"),
        BotCommand("waitfor12", "Wait for 12 players"),
        BotCommand("startgame", "Launch the game"),
        BotCommand("mycore", "View your core"),
        BotCommand("score", "View your score"),
        BotCommand("leaderboard", "View leaderboard"),
        BotCommand("status", "View game status"),
        BotCommand("cancelgame", "Cancel the game"),
    ])


def main():
    app = build_app()
    print("⚔️ CORE WAR: SHADOW PROTOCOL is running...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
