"""Seasonal system cog"""

import discord
from discord import app_commands
from discord.ext import commands, tasks
from datetime import datetime, timedelta

class SeasonalSystem(commands.Cog):
    """Handle seasonal content and events"""
    
    def __init__(self, bot):
        self.bot = bot
        self.season_check.start()
    
    def cog_unload(self):
        self.season_check.cancel()
    
    @tasks.loop(hours=24)
    async def season_check(self):
        """Check and update seasons daily"""
        # This would check current date against configured seasons
        # and enable/disable seasonal items accordingly
        pass
    
    @app_commands.command(name="season", description="View current season info")
    async def season_info(self, interaction: discord.Interaction):
        """Display current season information"""
        # Placeholder - would fetch active season from config
        embed = discord.Embed(
            title="🌤️ Current Season",
            description="Season 1: Spring Awakening",
            color=0x00ff00
        )
        embed.add_field(name="Active Until", value="March 31, 2025")
        embed.add_field(name="Seasonal Players", value="S1 Alex, S1 Jordan, S1 Casey")
        embed.add_field(name="Boost", value="Seasonal players are 2x more common!")
        
        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(SeasonalSystem(bot))