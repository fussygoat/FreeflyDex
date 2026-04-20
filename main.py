#!/usr/bin/env python3
"""
Freefly Discord Bot - Main Entry Point
A collectible engagement bot inspired by BallsDex
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

import asyncio
import logging
import sys
from pathlib import Path

import discord
from discord.ext import commands
import yaml
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('freefly.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# Load configuration
def load_config():
    config_path = Path(__file__).parent / "config.yml"
    if not config_path.exists():
        logger.error("config.yml not found! Please copy config.yml.example to config.yml and edit it.")
        sys.exit(1)
    
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

CONFIG = load_config()

# Override sensitive config from environment variables
if os.getenv('DISCORD_TOKEN'):
    CONFIG['bot']['token'] = os.getenv('DISCORD_TOKEN')
if os.getenv('POSTGRES_HOST'):
    CONFIG['database']['postgres']['host'] = os.getenv('POSTGRES_HOST')
if os.getenv('POSTGRES_PASSWORD'):
    CONFIG['database']['postgres']['password'] = os.getenv('POSTGRES_PASSWORD')

class FreeflyBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        
        super().__init__(
            command_prefix=commands.when_mentioned_or(CONFIG['bot']['command_prefix']),
            intents=intents,
            activity=discord.Game(name=CONFIG['bot']['activity']),
            status=discord.Status[CONFIG['bot']['status'].lower()]
        )
        
        self.config = CONFIG
        self.db = None  # Will be initialized in setup_hook
        self.redis = None
        
    async def setup_hook(self):
        """Setup database connections and load cogs"""
        logger.info("Setting up bot...")
        
        # Initialize database
        from bot.data.simple import SimpleDatabase
        self.db = SimpleDatabase()
        await self.db.initialize()
        
        # Initialize Redis
        import redis.asyncio as redis
        redis_config = self.config['database']['redis']
        self.redis = await redis.from_url(
            f"redis://{redis_config['host']}:{redis_config['port']}/{redis_config['db']}",
            password=redis_config['password'] or None,
            decode_responses=True
        )
        
        # Load all cogs
        cogs = [
            'bot.cogs.spawn',
            'bot.cogs.inventory',
            'bot.cogs.trading',
            'bot.cogs.crafting',
            'bot.cogs.collections',
            'bot.cogs.admin',
            'bot.cogs.user',
            'bot.cogs.seasonal'
        ]
        
        for cog in cogs:
            try:
                await self.load_extension(cog)
                logger.info(f"Loaded cog: {cog}")
            except Exception as e:
                logger.error(f"Failed to load cog {cog}: {e}")
        
        # Sync slash commands
        if self.config['debug']['enabled'] and self.config['debug']['test_guild_id']:
            guild = discord.Object(id=int(self.config['debug']['test_guild_id']))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
            logger.info(f"Synced commands to test guild: {guild.id}")
        else:
            await self.tree.sync()
            logger.info("Synced global commands")
        
        logger.info("Bot setup complete!")
    
    async def on_ready(self):
        """Called when bot is ready"""
        logger.info(f"Logged in as {self.user} (ID: {self.user.id})")
        logger.info(f"Connected to {len(self.guilds)} guilds")
        
        # Set bot status
        await self.change_presence(
            activity=discord.Game(name=self.config['bot']['activity']),
            status=discord.Status[self.config['bot']['status'].lower()]
        )
    
    async def on_command_error(self, ctx, error):
        """Global error handler"""
        if isinstance(error, commands.CommandNotFound):
            return
        elif isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ You don't have permission to use this command.", ephemeral=True)
        elif isinstance(error, commands.CommandOnCooldown):
            await ctx.send(f"⏰ Command on cooldown. Try again in {error.retry_after:.1f} seconds.", ephemeral=True)
        else:
            logger.error(f"Command error: {error}", exc_info=True)
            await ctx.send("❌ An unexpected error occurred. The developers have been notified.", ephemeral=True)
    
    async def close(self):
        """Cleanup on shutdown"""
        if self.db:
            await self.db.close()
        if self.redis:
            await self.redis.close()
        await super().close()

def main():
    """Main entry point"""
    bot = FreeflyBot()
    
    try:
        token = CONFIG['bot']['token']
        if token == "":
            logger.error("Please set your bot token in config.yml or .env file!")
            sys.exit(1)
        
        bot.run(token)
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)

if __name__ == "__main__":
    main()