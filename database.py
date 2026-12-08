import sqlite3

# Initialize the database and create the necessary tables if they don't exist

DB_NAME = "bot.db"

def get_connection():
    return sqlite3.connect(DB_NAME)

def initialize_database():
    conn = get_connection()
    cursor = conn.cursor()

    # Create the table for scheduled_actions if it doesn't exist
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS scheduled_actions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action_type TEXT NOT NULL,
            channel_id INTEGER NOT NULL,
            scheduled_time TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending'
        )
    """)

    # Create the table for characters if it doesn't exist
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS characters (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        guild_id INTEGER NOT NULL,
        name TEXT NOT NULL COLLATE NOCASE,
        avatar_url TEXT NOT NULL,
        UNIQUE(guild_id, name)
    )
""")

    # Check which columns already exist
    existing_columns = {
        row[1] for row in cursor.execute(
            "PRAGMA table_info(scheduled_actions)"
        ).fetchall()
    }

    # Add any missing columns
    if "character_name" not in existing_columns:
        cursor.execute(
            "ALTER TABLE scheduled_actions ADD COLUMN character_name TEXT"
        )

    if "avatar_url" not in existing_columns:
        cursor.execute(
            "ALTER TABLE scheduled_actions ADD COLUMN avatar_url TEXT"
        )

    if "message" not in existing_columns:
        cursor.execute(
            "ALTER TABLE scheduled_actions ADD COLUMN message TEXT"
        )

    conn.commit()
    conn.close()

# Functions to add scheduled actions
def add_scheduled_action(
    action_type,
    channel_id,
    scheduled_time,
    character_name,
    avatar_url,
    message
):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO scheduled_actions (
            action_type,
            channel_id,
            scheduled_time,
            character_name,
            avatar_url,
            message
        )
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        action_type,
        channel_id,
        scheduled_time,
        character_name,
        avatar_url,
        message
    ))

    conn.commit()
    conn.close()

# Functions to retrieve pending actions
def get_pending_actions():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            id,
            action_type,
            channel_id,
            scheduled_time,
            character_name,
            avatar_url,
            message
        FROM scheduled_actions
        WHERE status = 'pending'
    """)

    actions = cursor.fetchall()

    conn.close()
    return actions

# Function to mark an action as completed
def complete_scheduled_action(action_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE scheduled_actions
        SET status = 'completed'
        WHERE id = ?
    """, (action_id,))

    conn.commit()
    conn.close()

# Functions to manage characters
def add_character(guild_id, name, avatar_url):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO characters (guild_id, name, avatar_url)
        VALUES (?, ?, ?)
    """, (guild_id, name, avatar_url))

    conn.commit()
    conn.close()

# Function to retrieve a character by name and guild_id
def get_character(guild_id, name):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT name, avatar_url
        FROM characters
        WHERE guild_id = ? AND name = ?
    """, (guild_id, name))

    character = cursor.fetchone()
    conn.close()

    return character

def get_all_characters(guild_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT name, avatar_url
        FROM characters
        WHERE guild_id = ?
        ORDER BY name COLLATE NOCASE
    """, (guild_id,))

    characters = cursor.fetchall()
    conn.close()

    return characters

def edit_character(guild_id, current_name, new_name=None, new_avatar_url=None):
    conn = get_connection()
    cursor = conn.cursor()

    if new_name is not None:
        cursor.execute("""
            UPDATE characters
            SET name = ?
            WHERE guild_id = ? AND name = ?
        """, (new_name, guild_id, current_name))

    if new_avatar_url is not None:
        cursor.execute("""
            UPDATE characters
            SET avatar_url = ?
            WHERE guild_id = ? AND name = ?
        """, (new_avatar_url, guild_id, current_name if new_name is None else new_name))

    conn.commit()
    conn.close()