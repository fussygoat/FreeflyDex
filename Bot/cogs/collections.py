"""Collection system cog"""

import discord
from discord import app_commands
from discord.ext import commands

class CollectionSystem(commands.Cog):
    """Track and reward collections"""
    
    def __init__(self, bot):
        self.bot = bot
    
    @app_commands.command(name="collections", description="View available collections")
    async def list_collections(self, interaction: discord.Interaction):
        """List all collections"""
        collections = await self.bot.db.fetch("SELECT * FROM collections")
        
        if not collections:
            await interaction.response.send_message("No collections available yet!")
            return
        
        embed = discord.Embed(title="📚 Collections", color=0x9b59b6)
        
        for collection in collections:
            embed.add_field(
                name=collection['name'],
                value=f"{collection['description'] or 'No description'}\nReward: {collection['reward_points']} points",
                inline=False
            )
        
        await interaction.response.send_message(embed=embed)
    
    @app_commands.command(name="collection", description="View your progress in a collection")
    @app_commands.describe(name="Collection name")
    async def view_collection(self, interaction: discord.Interaction, name: str):
        """View progress for a specific collection"""
        collection = await self.bot.db.fetchrow(
            "SELECT * FROM collections WHERE name ILIKE $1",
            name
        )
        
        if not collection:
            await interaction.response.send_message(f"❌ Collection '{name}' not found!")
            return
        
        user = await self.bot.db.get_user(interaction.user.id)
        if not user:
            await interaction.response.send_message("You haven't caught anything yet!")
            return
        
        # Get user's items with required tags
        required_tags = collection['required_tags']
        
        owned_items = await self.bot.db.fetch(
            """SELECT DISTINCT i.name, i.display_name, ii.tags
               FROM item_instances ii
               JOIN items i ON ii.item_id = i.id
               WHERE ii.owner_id = $1 AND ii.tags && $2::text[]""",
            user['id'], required_tags
        )
        
        completed_tags = set()
        for item in owned_items:
            for tag in item['tags']:
                if tag in required_tags:
                    completed_tags.add(tag)
        
        missing = set(required_tags) - completed_tags
        
        embed = discord.Embed(
            title=f"📖 {collection['name']} Collection",
            description=collection['description'] or "",
            color=0x00ff00 if not missing else 0xff0000
        )
        
        embed.add_field(
            name="Progress",
            value=f"{len(completed_tags)}/{len(required_tags)} tags collected",
            inline=False
        )
        
        if missing:
            embed.add_field(name="Missing Tags", value=", ".join(missing), inline=False)
        
        embed.add_field(name="Reward", value=f"{collection['reward_points']} points", inline=True)
        
        # Check if completed
        if not missing:
            completed = await self.bot.db.fetchrow(
                "SELECT * FROM collection_progress WHERE user_id = $1 AND collection_id = $2 AND completed = TRUE",
                user['id'], collection['id']
            )
            
            if not completed:
                # Award points
                await self.bot.db.add_points(interaction.user.id, collection['reward_points'])
                await self.bot.db.execute(
                    "INSERT INTO collection_progress (user_id, collection_id, completed) VALUES ($1, $2, TRUE)",
                    user['id'], collection['id']
                )
                embed.add_field(name="🎉 COMPLETED!", value=f"You earned {collection['reward_points']} points!", inline=False)
        
        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(CollectionSystem(bot))