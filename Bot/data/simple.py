"""Simple SQLite database for testing"""
import sqlite3
import json
from pathlib import Path

class SimpleDatabase:
    def __init__(self):
        self.conn = sqlite3.connect('freefly.db')
        self.cursor = self.conn.cursor()
        self.setup_tables()

    def setup_tables(self):
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                discord_id INTEGER UNIQUE,
                username TEXT,
                global_points INTEGER DEFAULT 0,
                total_catches INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE,
                display_name TEXT,
                item_type TEXT,
                base_rarity TEXT,
                spawn_weight INTEGER DEFAULT 100,
                is_enabled BOOLEAN DEFAULT 1
            )
        ''')

        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS item_instances (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                instance_number INTEGER,
                item_id INTEGER,
                owner_id INTEGER,
                variant TEXT DEFAULT 'normal',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS active_spawns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER,
                channel_id INTEGER,awa
                instance_id INTEGER,
                message_id INTEGER
            )
        ''')

        self.conn.commit()

        self.cursor.execute("SELECT COUNT(*) FROM items")
        if self.cursor.fetchone()[0] == 0:
            test_items = [
                ('freefly_alex', 'Alex', 'Player', 'Common', 1000),
                ('freefly_sky_king', 'Sky King', 'Player', 'Legendary', 20),
                ('freefly_thunder', 'Thunder', 'Power', 'Epic', 80),
            ]
            for item in test_items:
                self.cursor.execute(
                    "INSERT INTO items (name, display_name, item_type, base_rarity, spawn_weight) VALUES (?,?,?,?,?)",
                    item
                )
            self.conn.commit()
            print("✅ Added test items to database")

    async def initialize(self):
        pass

    async def close(self):
        self.conn.close()

    async def fetch(self, query, *args):
        query = query.replace('$1', '?').replace('$2', '?').replace('$3', '?')
        self.cursor.execute(query, args)
        return self.cursor.fetchall()

    async def fetchrow(self, query, *args):
        query = query.replace('$1', '?').replace('$2', '?').replace('$3', '?')
        self.cursor.execute(query, args)
        return self.cursor.fetchone()

    async def fetchval(self, query, *args):
        query = query.replace('$1', '?').replace('$2', '?').replace('$3', '?')
        self.cursor.execute(query, args)
        result = self.cursor.fetchone()
        return result[0] if result else None

    async def execute(self, query, *args):
        query = query.replace('$1', '?').replace('$2', '?').replace('$3', '?')
        self.cursor.execute(query, args)
        self.conn.commit()

    async def get_user(self, discord_id):
        self.cursor.execute("SELECT * FROM users WHERE discord_id = ?", (discord_id,))
        return self.cursor.fetchone()

    async def create_user(self, discord_id, username):
        try:
            self.cursor.execute(
                "INSERT INTO users (discord_id, username) VALUES (?,?)",
                (discord_id, username)
            )
            self.conn.commit()
        except:
            pass
        return await self.get_user(discord_id)

    async def get_active_spawn(self, guild_id):
        self.cursor.execute("SELECT * FROM active_spawns WHERE guild_id = ?", (guild_id,))
        return self.cursor.fetchone()

    async def create_active_spawn(self, guild_id, channel_id, instance_id, message_id):
        self.cursor.execute(
            "INSERT INTO active_spawns (guild_id, channel_id, instance_id, message_id) VALUES (?, ?, ?, ?)",
            (guild_id, channel_id, instance_id, message_id)
        )
        self.conn.commit()

    async def delete_active_spawn(self, guild_id):
        self.cursor.execute("DELETE FROM active_spawns WHERE guild_id = ?", (guild_id,))
        self.conn.commit()

    async def create_item_instance(self, item_id, owner_id, variant):
        self.cursor.execute(
            "SELECT COALESCE(MAX(instance_number), 0) + 1 FROM item_instances WHERE item_id = ?",
            (item_id,)
        )
        instance_number = self.cursor.fetchone()[0]
        self.cursor.execute(
            "INSERT INTO item_instances (instance_number, item_id, owner_id, variant) VALUES (?, ?, ?, ?)",
            (instance_number, item_id, owner_id, variant)
        )
        self.conn.commit()
        return self.cursor.lastrowid

    async def transfer_item(self, instance_id, owner_id, action):
        self.cursor.execute("UPDATE item_instances SET owner_id = ? WHERE id = ?", (owner_id, instance_id))
        self.conn.commit()

    async def add_points(self, discord_id, points):
        self.cursor.execute("UPDATE users SET global_points = global_points + ? WHERE discord_id = ?", (points, discord_id))
        self.conn.commit()
        return points

    async def get_guild_config(self, guild_id):
        return {}