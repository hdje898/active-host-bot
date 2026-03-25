import discord
from discord.ext import commands
from discord import app_commands
import os

# ── CONFIG ──────────────────────────────────────────────────────────────────
BOT_TOKEN       = "Bot_token"
ACTIVE_ROLE_NAME = "Active Host"          # Role to assign/remove
PING_CHANNEL_ID  = 1486266779373142057     # Channel to send the ping in
STATUS_CHANNEL_ID = 1486262505327165581    # Channel where the status panel lives (can be same as ping channel)
# ────────────────────────────────────────────────────────────────────────────

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Stores the message ID of the live status panel so we can edit it
status_message_id: int | None = None


# ── HELPERS ──────────────────────────────────────────────────────────────────

def get_active_role(guild: discord.Guild) -> discord.Role | None:
    return discord.utils.get(guild.roles, name=ACTIVE_ROLE_NAME)


async def get_or_create_role(guild: discord.Guild) -> discord.Role:
    role = get_active_role(guild)
    if not role:
        role = await guild.create_role(
            name=ACTIVE_ROLE_NAME,
            colour=discord.Colour.green(),
            mentionable=True,
            reason="Created by Active Host bot",
        )
    return role


async def refresh_status_panel(guild: discord.Guild):
    """Edit the pinned status message with the current active host list."""
    global status_message_id

    channel = bot.get_channel(STATUS_CHANNEL_ID)
    if not channel:
        return

    role = get_active_role(guild)
    active_members = role.members if role else []

    if active_members:
        names = "\n".join(f"🟢 {m.display_name}" for m in active_members)
        description = f"**{len(active_members)} host(s) currently active:**\n{names}"
    else:
        description = "No hosts are currently active."

    embed = discord.Embed(
        title="🎮 Active Host Board",
        description=description,
        colour=discord.Colour.blurple(),
    )
    embed.set_footer(text="Use the buttons below to toggle your status.")

    view = HostToggleView()

    # Try to edit existing panel; otherwise post a new one
    if status_message_id:
        try:
            msg = await channel.fetch_message(status_message_id)
            await msg.edit(embed=embed, view=view)
            return
        except discord.NotFound:
            pass

    msg = await channel.send(embed=embed, view=view)
    status_message_id = msg.id


# ── BUTTONS ──────────────────────────────────────────────────────────────────

class HostToggleView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)   # Persistent across restarts

    @discord.ui.button(
        label="▶ Go Active",
        style=discord.ButtonStyle.success,
        custom_id="host_go_active",
        emoji="🟢",
    )
    async def go_active(self, interaction: discord.Interaction, button: discord.ui.Button):
        role = await get_or_create_role(interaction.guild)

        if role in interaction.user.roles:
            await interaction.response.send_message(
                "You're already marked as an active host!", ephemeral=True
            )
            return

        await interaction.user.add_roles(role, reason="User became an active host")

        # Send ping to the ping channel
        ping_channel = bot.get_channel(PING_CHANNEL_ID)
        if ping_channel:
            await ping_channel.send(
                f"📢 **{interaction.user.display_name}** is now an active host! "
                f"Feel free to reach out to them."
            )

        await interaction.response.send_message(
            f"✅ You've been given the **{ACTIVE_ROLE_NAME}** role!", ephemeral=True
        )
        await refresh_status_panel(interaction.guild)

    @discord.ui.button(
        label="⏹ Go Inactive",
        style=discord.ButtonStyle.danger,
        custom_id="host_go_inactive",
        emoji="🔴",
    )
    async def go_inactive(self, interaction: discord.Interaction, button: discord.ui.Button):
        role = get_active_role(interaction.guild)

        if not role or role not in interaction.user.roles:
            await interaction.response.send_message(
                "You don't have the active host role right now.", ephemeral=True
            )
            return

        await interaction.user.remove_roles(role, reason="User stopped hosting")
        await interaction.response.send_message(
            f"👋 You've been removed from **{ACTIVE_ROLE_NAME}**. Thanks for hosting!",
            ephemeral=True,
        )
        await refresh_status_panel(interaction.guild)


# ── SLASH COMMAND: post the panel ────────────────────────────────────────────

@bot.tree.command(name="hostpanel", description="Post (or re-post) the Active Host control panel.")
@app_commands.checks.has_permissions(manage_roles=True)
async def hostpanel(interaction: discord.Interaction):
    global status_message_id
    status_message_id = None          # Force a fresh post
    await refresh_status_panel(interaction.guild)
    await interaction.response.send_message("✅ Panel posted!", ephemeral=True)


# ── STARTUP ──────────────────────────────────────────────────────────────────

@bot.event
async def on_ready():
    # Re-register the persistent view so buttons work after a restart
    bot.add_view(HostToggleView())
    await bot.tree.sync()
    print(f"Logged in as {bot.user} (ID: {bot.user.id})")
    print("Active Host bot is ready.")


bot.run(BOT_TOKEN)
