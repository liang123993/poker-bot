"""
Poker Buy-In Tracker Discord Bot
--------------------------------
Tracks buy-ins per player per CHANNEL/THREAD (each chat = separate game).

Commands (prefix = !):
  !buyin <n> <amount>              Add a buy-in for a player
  !total <n>                       Show one player's buy-ins as "25 + 25 = 50"
  !all                                Show all players' buy-ins for this game
  !undo <n>                        Remove the most recent buy-in for a player
  !remove <n> <amount> <reason>    Remove a specific buy-in with a reason
  !reset <n>                       Clear one player (omit name to clear game)
"""

import json
import os
from pathlib import Path

import discord
from discord.ext import commands

# ---- Config ----
TOKEN = os.getenv("DISCORD_TOKEN")
DATA_FILE = Path(__file__).parent / "buyins.json"
PREFIX = "!"

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix=PREFIX, intents=intents, help_command=None)

# ---- Storage ----
# { channel_id: { lowercased_name: {"display_name": str, "amounts": [float, ...]} } }
def load_data() -> dict:
    if DATA_FILE.exists():
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    return {}

def save_data(data: dict) -> None:
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)

buyins = load_data()

def game_key(ctx) -> str:
    # Use channel/thread ID so each chat is a separate game
    return str(ctx.channel.id)

def fmt_amount(x: float) -> str:
    return f"{x:g}"

def format_player_line(display_name: str, amounts: list) -> str:
    if not amounts:
        return f"**{display_name}**: no buy-ins"
    breakdown = " + ".join(fmt_amount(a) for a in amounts)
    total = sum(amounts)
    return f"**{display_name}**: {breakdown} = **{fmt_amount(total)}**"

# ---- Events ----
@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} (id: {bot.user.id})")
    print(f"Tracking buy-ins in {len(buyins)} game(s)")

# ---- Commands ----
@bot.command(name="buyin")
async def buyin(ctx, name: str, amount: float):
    """Add a buy-in. Usage: !buyin John 25"""
    if amount <= 0:
        await ctx.send("Amount must be greater than 0.")
        return

    gid = game_key(ctx)
    buyins.setdefault(gid, {})
    key = name.lower()
    if key not in buyins[gid]:
        buyins[gid][key] = {"display_name": name, "amounts": []}
    buyins[gid][key]["amounts"].append(amount)
    save_data(buyins)

    data = buyins[gid][key]
    await ctx.send(format_player_line(data["display_name"], data["amounts"]))

@bot.command(name="total")
async def total(ctx, name: str):
    """Show a player's buy-ins. Usage: !total John"""
    gid = game_key(ctx)
    key = name.lower()
    if gid not in buyins or key not in buyins[gid]:
        await ctx.send(f"No buy-ins recorded for **{name}** in this game.")
        return
    data = buyins[gid][key]
    await ctx.send(format_player_line(data["display_name"], data["amounts"]))

@bot.command(name="all")
async def all_totals(ctx):
    """Show every player's buy-ins for this game. Usage: !all"""
    gid = game_key(ctx)
    if gid not in buyins or not buyins[gid]:
        await ctx.send("No buy-ins recorded in this game yet.")
        return

    lines = ["**All buy-ins (this game):**"]
    sorted_players = sorted(
        buyins[gid].values(),
        key=lambda d: sum(d["amounts"]),
        reverse=True,
    )
    for data in sorted_players:
        lines.append(format_player_line(data["display_name"], data["amounts"]))

    grand_total = sum(sum(d["amounts"]) for d in buyins[gid].values())
    lines.append(f"\n**Pot total: {fmt_amount(grand_total)}**")
    await ctx.send("\n".join(lines))

@bot.command(name="undo")
async def undo(ctx, name: str):
    """Remove the most recent buy-in. Usage: !undo John"""
    gid = game_key(ctx)
    key = name.lower()
    if gid not in buyins or key not in buyins[gid] or not buyins[gid][key]["amounts"]:
        await ctx.send(f"Nothing to undo for **{name}**.")
        return
    removed = buyins[gid][key]["amounts"].pop()
    save_data(buyins)
    data = buyins[gid][key]
    await ctx.send(
        f"Removed last buy-in of {fmt_amount(removed)} from **{data['display_name']}**.\n"
        + format_player_line(data["display_name"], data["amounts"])
    )

@bot.command(name="remove")
async def remove(ctx, name: str, amount: float, *, reason: str):
    """Remove a specific buy-in with a reason. Usage: !remove John 25 typo"""
    gid = game_key(ctx)
    key = name.lower()
    if gid not in buyins or key not in buyins[gid]:
        await ctx.send(f"No buy-ins recorded for **{name}** in this game.")
        return
    amounts = buyins[gid][key]["amounts"]
    if amount not in amounts:
        await ctx.send(f"**{name}** has no buy-in of {fmt_amount(amount)} to remove.")
        return
    amounts.remove(amount)
    save_data(buyins)
    data = buyins[gid][key]
    await ctx.send(
        f"Removed a buy-in of {fmt_amount(amount)} from **{data['display_name']}** "
        f"— reason: *{reason}*\n"
        + format_player_line(data["display_name"], data["amounts"])
    )

@bot.command(name="reset")
async def reset(ctx, name: str = None):
    """Clear a player (or everyone in this game if no name). Usage: !reset [John]"""
    gid = game_key(ctx)
    if gid not in buyins or not buyins[gid]:
        await ctx.send("Nothing to reset in this game.")
        return

    if name is None:
        buyins[gid] = {}
        save_data(buyins)
        await ctx.send("Cleared all buy-ins for this game.")
        return

    key = name.lower()
    if key in buyins[gid]:
        del buyins[gid][key]
        save_data(buyins)
        await ctx.send(f"Cleared buy-ins for **{name}** in this game.")
    else:
        await ctx.send(f"No buy-ins found for **{name}** in this game.")

@bot.command(name="help")
async def help_cmd(ctx):
    await ctx.send(
        "**Poker Buy-In Bot** (each chat/thread = separate game)\n"
        "`!buyin <n> <amount>` — add a buy-in\n"
        "`!total <n>` — show a player's buy-ins\n"
        "`!all` — show everyone's buy-ins for this game\n"
        "`!undo <n>` — remove the most recent buy-in\n"
        "`!remove <n> <amount> <reason>` — remove a specific buy-in with a reason\n"
        "`!reset [name]` — clear a player (or the whole game)"
    )

# ---- Error handling ----
@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"Missing argument: `{error.param.name}`. Try `!help`.")
    elif isinstance(error, commands.BadArgument):
        await ctx.send("Bad argument — amounts must be numbers. Example: `!buyin John 25`")
    elif isinstance(error, commands.CommandNotFound):
        pass
    else:
        await ctx.send(f"Error: {error}")
        raise error

if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("Set the DISCORD_TOKEN environment variable before running.")
    bot.run(TOKEN)