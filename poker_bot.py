"""
Poker Buy-In Tracker Discord Bot
--------------------------------
Tracks buy-ins per player per server. Works in channels AND threads.

Commands (prefix = !):
  !buyin <name> <amount>   Add a buy-in for a player
  !total <name>            Show one player's buy-ins as "25 + 25 = 50"
  !all                     Show all players' buy-ins for this server
  !undo <name>             Remove the most recent buy-in for a player
  !remove <name> <amount>  Remove a specific buy-in amount for a player
  !reset <name>            Clear one player's history (omit name to clear everyone)
"""

import json
import os
from pathlib import Path

import discord
from discord.ext import commands

# ---- Config ----
TOKEN = os.getenv("DISCORD_TOKEN")  # set this in your environment
DATA_FILE = Path(__file__).parent / "buyins.json"
PREFIX = "!"

# ---- Intents (message_content is required for prefix commands) ----
intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix=PREFIX, intents=intents, help_command=None)

# ---- Storage ----
# { guild_id: { lowercased_name: {"display_name": str, "amounts": [float, ...]} } }
def load_data() -> dict:
    if DATA_FILE.exists():
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    return {}

def save_data(data: dict) -> None:
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)

buyins = load_data()

def guild_key(ctx) -> str:
    # Threads share the parent guild, so this works in both channels and threads
    return str(ctx.guild.id) if ctx.guild else "dm"

def fmt_amount(x: float) -> str:
    # Clean formatting: 25 instead of 25.0, but keep decimals when needed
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
    print(f"Tracking buy-ins in {len(buyins)} server(s)")

# ---- Commands ----
@bot.command(name="buyin")
async def buyin(ctx, name: str, amount: float):
    """Add a buy-in. Usage: !buyin John 25"""
    if amount <= 0:
        await ctx.send("Amount must be greater than 0.")
        return

    gid = guild_key(ctx)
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
    gid = guild_key(ctx)
    key = name.lower()
    if gid not in buyins or key not in buyins[gid]:
        await ctx.send(f"No buy-ins recorded for **{name}**.")
        return
    data = buyins[gid][key]
    await ctx.send(format_player_line(data["display_name"], data["amounts"]))

@bot.command(name="all")
async def all_totals(ctx):
    """Show every player's buy-ins for this server. Usage: !all"""
    gid = guild_key(ctx)
    if gid not in buyins or not buyins[gid]:
        await ctx.send("No buy-ins recorded yet.")
        return

    lines = ["**All buy-ins:**"]
    # Sort by total descending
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
    gid = guild_key(ctx)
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
async def remove(ctx, name: str, amount: float):
    """Remove one specific buy-in amount. Usage: !remove John 25"""
    gid = guild_key(ctx)
    key = name.lower()
    if gid not in buyins or key not in buyins[gid]:
        await ctx.send(f"No buy-ins recorded for **{name}**.")
        return
    amounts = buyins[gid][key]["amounts"]
    if amount not in amounts:
        await ctx.send(f"**{name}** has no buy-in of {fmt_amount(amount)} to remove.")
        return
    amounts.remove(amount)
    save_data(buyins)
    data = buyins[gid][key]
    await ctx.send(
        f"Removed a buy-in of {fmt_amount(amount)} from **{data['display_name']}**.\n"
        + format_player_line(data["display_name"], data["amounts"])
    )

@bot.command(name="reset")
async def reset(ctx, name: str = None):
    """Clear a player (or everyone if no name given). Usage: !reset [John]"""
    gid = guild_key(ctx)
    if gid not in buyins or not buyins[gid]:
        await ctx.send("Nothing to reset.")
        return

    if name is None:
        buyins[gid] = {}
        save_data(buyins)
        await ctx.send("Cleared all buy-ins for this server.")
        return

    key = name.lower()
    if key in buyins[gid]:
        del buyins[gid][key]
        save_data(buyins)
        await ctx.send(f"Cleared buy-ins for **{name}**.")
    else:
        await ctx.send(f"No buy-ins found for **{name}**.")

@bot.command(name="help")
async def help_cmd(ctx):
    await ctx.send(
        "**Poker Buy-In Bot**\n"
        "`!buyin <name> <amount>` — add a buy-in\n"
        "`!total <name>` — show a player's buy-ins\n"
        "`!all` — show everyone's buy-ins\n"
        "`!undo <name>` — remove the most recent buy-in\n"
        "`!remove <name> <amount>` — remove a specific buy-in\n"
        "`!reset [name]` — clear a player (or everyone)"
    )

# ---- Error handling ----
@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"Missing argument: `{error.param.name}`. Try `!help`.")
    elif isinstance(error, commands.BadArgument):
        await ctx.send("Bad argument — amounts must be numbers. Example: `!buyin John 25`")
    elif isinstance(error, commands.CommandNotFound):
        pass  # ignore unknown commands
    else:
        await ctx.send(f"Error: {error}")
        raise error

if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("Set the DISCORD_TOKEN environment variable before running.")
    bot.run(TOKEN)
