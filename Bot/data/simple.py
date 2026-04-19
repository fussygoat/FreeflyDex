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
        # Create all tables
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
        
        self.conn.commit()
        
        # Add some test items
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
    
    async def fetch(self, query, *args):
        query = query.replace('$1', '?').replace('$2', '?').replace('$3', '?')
        self.cursor.execute(query, args)
        return self.cursor.fetchall()
    
    async def fetchrow(self, query, *args):
        query = query.replace('$1', '?').replace('$2', '?').replace('$3', '?')
        self.cursor.execute(query, args)
        return self.cursor.fetchone()
    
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