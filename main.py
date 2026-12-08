import sqlite3
import discord
import os
from dotenv import load_dotenv
from discord.ext import commands 
from discord.ext import tasks
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import asyncio
from pathlib import Path
from database import(
    initialize_database,
    add_scheduled_action,
    get_pending_actions,
    complete_scheduled_action,
    add_character,
    get_character,
    edit_character,
    get_all_characters
)

# OPUS_PATH = (
#     Path(discord.__file__).parent
#     / "bin"
#     / "libopus-0.x64.dll"
# )

# discord.opus.load_opus(str(OPUS_PATH))
# print("Opus loaded:", discord.opus.is_loaded())

# FFMPEG_PATH = 
# SOUND_FILE = Path(__file__).parent / "sounds" / "test.mp3"

SERVER_TIMEZONE = ZoneInfo("America/New_York")

load_dotenv()
initialize_database()

token = os.getenv("DISCORD_TOKEN")

@tasks.loop(seconds=10)
async def scheduler():
    actions = get_pending_actions()

    for action in actions:
        (
            action_id,
            action_type,
            channel_id,
            scheduled_time,
            character_name,
            avatar_url,
            message
        ) = action

        scheduled_datetime = datetime.fromisoformat(scheduled_time)

        if datetime.now() >= scheduled_datetime:
            print(f"Action {action_id} is due!")

class Client(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        await self.tree.sync()

    async def on_ready(self):
        print(f"Logged on as {self.user}")

        if not scheduler.is_running():
            scheduler.start()


bot = Client()

# SCHEDULER ===========================================

@tasks.loop(seconds=10)
async def scheduler():
    actions = get_pending_actions()

    for action in actions:
        (
            action_id,
            action_type,
            channel_id,
            scheduled_time,
            character_name,
            avatar_url,
            message
        ) = action

        scheduled_datetime = datetime.fromisoformat(scheduled_time)

        # Treat timestamps without timezone information as UTC
        if scheduled_datetime.tzinfo is None:
            scheduled_datetime = scheduled_datetime.replace(
                tzinfo=timezone.utc
            )

        if scheduled_datetime <= datetime.now(timezone.utc):

            try:
                if action_type == "announcement":

                    channel = bot.get_channel(channel_id)

                    if channel is None:
                        channel = await bot.fetch_channel(channel_id)

                    await send_announcement(
                        channel,
                        character_name,
                        avatar_url,
                        message
                    )

                    complete_scheduled_action(action_id)

                    print(f"Executed scheduled action {action_id}")

                elif action_type == "channel_rename":
                    channel = bot.get_channel(channel_id)

                    if channel is None:
                        channel = await bot.fetch_channel(channel_id)

                    await channel.edit(name=message)

                    complete_scheduled_action(action_id)

                    print(f"Executed scheduled rename {action_id}")

                elif action_type == "vc_access":
                    channel = bot.get_channel(channel_id)

                    if channel is None:
                        channel = await bot.fetch_channel(channel_id)

                    everyone = channel.guild.default_role

                    overwrite = channel.overwrites_for(everyone)

                    if message == "disable" and overwrite.connect is not None:
                        print(
                            f"Skipped scheduled disable for {channel.name}: "
                            "Connect permission was changed."
                        )
                        complete_scheduled_action(action_id)
                        continue

                    if message == "disable":
                        await channel.set_permissions(
                            everyone,
                            connect=False
                        )

                    elif message == "enable":
                        await channel.set_permissions(
                            everyone,
                            connect=None
                        )

                    complete_scheduled_action(action_id)

                    print(f"Executed scheduled VC access change {action_id}")

            except Exception as error:
                print(f"Failed to execute action {action_id}: {error}")

async def character_autocomplete(
    interaction: discord.Interaction,
    current: str
):
    if interaction.guild is None:
        return []

    characters = get_all_characters(interaction.guild.id)

    return [
        discord.app_commands.Choice(name=name, value=name)
        for name, avatar_url in characters
        if current.lower() in name.lower()
    ][:25]

@bot.tree.command(
    name="character_create",
    description="Create a character for announcements"
)
async def character_create(
    interaction: discord.Interaction,
    name: str,
    avatar_url: str
):
    if interaction.guild is None:
        await interaction.response.send_message(
            "This command can only be used in a server.",
            ephemeral=True
        )
        return

    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message(
            "Only administrators can create characters.",
            ephemeral=True
        )
        return

    try:
        add_character(
            interaction.guild.id,
            name,
            avatar_url
        )

    except sqlite3.IntegrityError:
        await interaction.response.send_message(
            f"A character named **{name}** already exists.",
            ephemeral=True
        )
        return

    await interaction.response.send_message(
        f"Character **{name}** created successfully!",
        ephemeral=True
)

@bot.tree.command(name="hello", description="Say hello!")
async def hello(interaction: discord.Interaction):
    await interaction.response.send_message("Hello!")

async def send_announcement(channel, name, avatar_url, message):
    webhook = await channel.create_webhook(name="NPC Announcement")

    try:
        await webhook.send(
            content=message,
            username=name,
            avatar_url=avatar_url
        )
    finally:
        await webhook.delete()

@bot.tree.command(
    name="announce",
    description="Send an announcement as a saved character"
)
@discord.app_commands.autocomplete(character=character_autocomplete)
async def announce(
    interaction: discord.Interaction,
    character: str,
    message: str
):
    if interaction.guild is None:
        await interaction.response.send_message(
            "This command can only be used in a server.",
            ephemeral=True
        )
        return

    character_data = get_character(
        interaction.guild.id,
        character
    )

    if character_data is None:
        await interaction.response.send_message(
            f"Couldn't find a character named **{character}**.",
            ephemeral=True
        )
        return

    character_name, avatar_url = character_data

    await send_announcement(
        interaction.channel,
        character_name,
        avatar_url,
        message
    )

    await interaction.response.send_message(
        "Announcement sent!",
        ephemeral=True
    )

@bot.tree.command(
    name="schedule",
    description="Schedule a themed announcement"
)
@discord.app_commands.autocomplete(character=character_autocomplete)
async def schedule(
    interaction: discord.Interaction,
    character: str,
    message: str,
    date: str,
    time: str
):
    # Make sure this is being used in a server
    if interaction.guild is None:
        await interaction.response.send_message(
            "This command can only be used in a server.",
            ephemeral=True
        )
        return

    # Check administrator permissions
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message(
            "You need administrator permissions to schedule announcements.",
            ephemeral=True
        )
        return

    character_data = get_character(
    interaction.guild.id,
    character
)

    if character_data is None:
        await interaction.response.send_message(
            f"Couldn't find a character named **{character}**.",
            ephemeral=True
        )
        return

    character_name, avatar_url = character_data

    # Validate the scheduled time
    try:
        scheduled_datetime = datetime.strptime(
            f"{date} {time}",
            "%m/%d/%Y %I:%M %p"
        )

        scheduled_datetime = scheduled_datetime.replace(
            tzinfo=SERVER_TIMEZONE
        )

        scheduled_datetime = scheduled_datetime.astimezone(timezone.utc)

        if scheduled_datetime <= datetime.now(timezone.utc):
            await interaction.response.send_message(
                "The scheduled time must be in the future.",
                ephemeral=True
            )
            return

    except ValueError:
        await interaction.response.send_message(
            "Invalid date or time. Use MM/DD/YYYY and H:MM AM/PM.",
            ephemeral=True
        )
        return

    # Save the announcement in the database
    add_scheduled_action(
        "announcement",
        interaction.channel_id,
        scheduled_datetime.isoformat(),
        character_name,
        avatar_url,
        message
    )

    await interaction.response.send_message(
        f"Announcement scheduled for {scheduled_datetime.isoformat()}!",
        ephemeral=True
    )

@bot.tree.command(
    name="character_list",
    description="List all saved characters"
)
async def character_list(interaction: discord.Interaction):

    if interaction.guild is None:
        await interaction.response.send_message(
            "This command can only be used in a server.",
            ephemeral=True
        )
        return

    characters = get_all_characters(interaction.guild.id)

    if not characters:
        await interaction.response.send_message(
            "There are no saved characters yet.",
            ephemeral=True
        )
        return

    character_list_text = "\n".join(
        f"**{name}**" for name, avatar_url in characters
    )

    await interaction.response.send_message(
        f"**Saved Characters**\n{character_list_text}",
        ephemeral=True
    )

@bot.tree.command(
    name="character_edit",
    description="Edit a saved character"
)
@discord.app_commands.autocomplete(character=character_autocomplete)
async def character_edit(
    interaction: discord.Interaction,
    character: str,
    new_name: str = None,
    new_avatar_url: str = None
):
    if interaction.guild is None:
        await interaction.response.send_message(
            "This command can only be used in a server.",
            ephemeral=True
        )
        return

    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message(
            "Only administrators can edit characters.",
            ephemeral=True
        )
        return

    existing_character = get_character(
        interaction.guild.id,
        character
    )

    if existing_character is None:
        await interaction.response.send_message(
            f"Couldn't find a character named **{character}**.",
            ephemeral=True
        )
        return

    if new_name is None and new_avatar_url is None:
        await interaction.response.send_message(
            "You need to provide a new name, avatar URL, or both.",
            ephemeral=True
        )
        return

    try:
        edit_character(
            interaction.guild.id,
            character,
            new_name,
            new_avatar_url
        )

        await interaction.response.send_message(
            f"Character **{character}** updated successfully!",
            ephemeral=True
        )

    except sqlite3.IntegrityError:
        await interaction.response.send_message(
            f"A character named **{new_name}** already exists.",
            ephemeral=True
        )

# Event commands ========================================================

@bot.tree.command(
    name="channel_rename",
    description="Rename a voice channel"
)
async def channel_rename(
    interaction: discord.Interaction,
    channel: discord.VoiceChannel,
    new_name: str
):
    if interaction.guild is None:
        await interaction.response.send_message(
            "This command can only be used in a server.",
            ephemeral=True
        )
        return

    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message(
            "Only administrators can rename channels.",
            ephemeral=True
        )
        return

    try:
        await channel.edit(name=new_name)

        await interaction.response.send_message(
            f"Renamed **{channel.name}** to **{new_name}**.",
            ephemeral=True
        )

    except discord.Forbidden:
        await interaction.response.send_message(
            "I don't have permission to manage that channel.",
            ephemeral=True
        )

    except discord.HTTPException as error:
        await interaction.response.send_message(
            f"Discord couldn't rename the channel: {error}",
            ephemeral=True
        )

@bot.tree.command(
    name="schedule_rename",
    description="Schedule a voice channel rename"
)
async def schedule_rename(
    interaction: discord.Interaction,
    channel: discord.VoiceChannel,
    new_name: str,
    date: str,
    time: str
):
    if interaction.guild is None:
        await interaction.response.send_message(
            "This command can only be used in a server.",
            ephemeral=True
        )
        return

    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message(
            "Only administrators can schedule channel changes.",
            ephemeral=True
        )
        return

    try:
        scheduled_datetime = datetime.strptime(
            f"{date} {time}",
            "%m/%d/%Y %I:%M %p"
        )

        scheduled_datetime = scheduled_datetime.replace(
            tzinfo=SERVER_TIMEZONE
        )

        scheduled_datetime = scheduled_datetime.astimezone(timezone.utc)

    except ValueError:
        await interaction.response.send_message(
            "Invalid date or time. Use MM/DD/YYYY and HH:MM AM/PM.",
            ephemeral=True
        )
        return

    if scheduled_datetime <= datetime.now(timezone.utc):
        await interaction.response.send_message(
            "Please choose a future date and time.",
            ephemeral=True
        )
        return

    add_scheduled_action(
        "channel_rename",
        channel.id,
        scheduled_datetime.isoformat(),
        None,
        None,
        new_name
    )

    await interaction.response.send_message(
        f"Scheduled **{channel.name}** to be renamed to "
        f"**{new_name}** at {date} {time}.",
        ephemeral=True
    )

@bot.tree.command(
    name="schedule_vc_access",
    description="Schedule enabling or disabling a voice channel"
)
async def schedule_vc_access(
    interaction: discord.Interaction,
    channel: discord.VoiceChannel,
    access: str,
    date: str,
    time: str
):
    if interaction.guild is None:
        await interaction.response.send_message(
            "This command can only be used in a server.",
            ephemeral=True
        )
        return

    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message(
            "Only administrators can schedule channel changes.",
            ephemeral=True
        )
        return

    overwrite = channel.overwrites_for(
    interaction.guild.default_role
)

    if overwrite.connect is not None:
        await interaction.response.send_message(
            "This channel has a custom Connect permission "
            "for @everyone. Scheduled access changes are "
            "not supported for this channel.",
            ephemeral=True
        )
        return

    if access.lower() not in ["enable", "disable"]:
        await interaction.response.send_message(
            "Access must be either enable or disable.",
            ephemeral=True
        )
        return

    try:
        scheduled_datetime = datetime.strptime(
            f"{date} {time}",
            "%m/%d/%Y %I:%M %p"
        )

        scheduled_datetime = scheduled_datetime.replace(
            tzinfo=SERVER_TIMEZONE
        )

        scheduled_datetime = scheduled_datetime.astimezone(timezone.utc)

    except ValueError:
        await interaction.response.send_message(
            "Invalid date or time. Use MM/DD/YYYY and HH:MM AM/PM.",
            ephemeral=True
        )
        return

    if scheduled_datetime <= datetime.now(timezone.utc):
        await interaction.response.send_message(
            "Please choose a future date and time.",
            ephemeral=True
        )
        return

    add_scheduled_action(
        "vc_access",
        channel.id,
        scheduled_datetime.isoformat(),
        None,
        None,
        access.lower()
    )

    await interaction.response.send_message(
        f"Scheduled **{channel.name}** to be "
        f"**{access.lower()}d** at {date} {time}.",
        ephemeral=True
    )    

# @bot.tree.command(
#     name="play_sound",
#     description="Make the bot play a sound in a voice channel"
# )
# async def play_sound(
#     interaction: discord.Interaction,
#     channel: discord.VoiceChannel
# ):
#     if interaction.guild is None:
#         await interaction.response.send_message(
#             "This command can only be used in a server.",
#             ephemeral=True
#         )
#         return

#     if not interaction.user.guild_permissions.administrator:
#         await interaction.response.send_message(
#             "Only administrators can play sounds.",
#             ephemeral=True
#         )
#         return

#     if not SOUND_FILE.exists():
#         await interaction.response.send_message(
#             "The sound file could not be found.",
#             ephemeral=True
#         )
#         return

#     if interaction.guild.voice_client is not None:
#         await interaction.response.send_message(
#             "The bot is already connected to a voice channel.",
#             ephemeral=True
#         )
#         return

#     await interaction.response.defer(ephemeral=True)

#     try:
#         voice_client = await channel.connect()

#         print("Voice connected:", voice_client.is_connected())
#         print("Voice playing:", voice_client.is_playing())
        
#         playback_finished = asyncio.Event()
#         loop = asyncio.get_running_loop()

#         source = discord.FFmpegPCMAudio(
#             "sine=frequency=440:duration=5",
#             executable=FFMPEG_PATH,
#             before_options="-f lavfi"
#         )

#         def after_playback(error):
#             print("Playback callback reached.")
#             print("Playback error:", error)

#             loop.call_soon_threadsafe(playback_finished.set)

#         voice_client.play(
#             source,
#             after=after_playback
#         )

#         print("Voice playing after start:", voice_client.is_playing())

#         await interaction.followup.send(
#             f"Playing sound in **{channel.name}**!",
#             ephemeral=True
#         )

#         await playback_finished.wait()

#         await voice_client.disconnect()

#         print("Sound playback finished.")

#     except discord.Forbidden:
#         await interaction.followup.send(
#             "I don't have permission to join or speak in that channel.",
#             ephemeral=True
#         )

#     except Exception as error:
#         print(f"Voice playback failed: {error}")

#         if interaction.guild.voice_client is not None:
#             await interaction.guild.voice_client.disconnect()

#         await interaction.followup.send(
#             "Something went wrong while playing the sound.",
#             ephemeral=True
#         )

# End of commands ========================================================

if not token:
    raise RuntimeError("Discord token not found!")

bot.run(token)