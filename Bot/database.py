"""Custom bot client extensions"""

import discord
from discord.ext import commands
from typing import Optional, Dict, Any

class FreeflyContext(commands.Context):
    """Custom context with additional helpers"""
    
    @property
    async def db(self):
        return self.bot.db
    
    @property
    async def redis(self):
        return self.bot.redis
    
    async def send_embed(self, title: str, description: str, color: int = 0x00ff00, **kwargs):
        """Send an embed with standard formatting"""
        embed = discord.Embed(
            title=title,
            description=description,
            color=color,
            **kwargs
        )
        return await self.send(embed=embed)
    
    async def success(self, message: str):
        """Send a success message"""
        return await self.send_embed("✅ Success", message, 0x00ff00)
    
    async def error(self, message: str):
        """Send an error message"""
        return await self.send_embed("❌ Error", message, 0xff0000)
    
    async def info(self, message: str):
        """Send an info message"""
        return await self.send_embed("ℹ️ Info", message, 0x3498db)

class FreeflyBot(commands.Bot):
    """Extended bot class with additional functionality"""
    
    async def get_context(self, message, *, cls=FreeflyContext):
        return await super().get_context(message, cls=cls)
    
    async def get_user_from_discord_id(self, discord_id: int):
        """Get or create user from database"""
        return await self.db.fetchrow(
            "SELECT * FROM users WHERE discord_id = $1",
            discord_id
        )
    
    async def ensure_user(self, discord_id: int, username: str):
        """Ensure user exists in database"""
        user = await self.get_user_from_discord_id(discord_id)
        if not user:
            user = await self.db.fetchrow(
                """INSERT INTO users (discord_id, username) 
                   VALUES ($1, $2) 
                   ON CONFLICT (discord_id) DO UPDATE SET username = $2
                   RETURNING *""",
                discord_id, username
            )
        return user