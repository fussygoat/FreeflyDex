"""User commands - profile, leaderboard, flex, etc."""

import discord
from discord import app_commands
from discord.ext import commands
from typing import Optional

class UserCommands(commands.Cog):
    """User-facing commands for progression and social features"""
    
    def __init__(self, bot):
        self.bot = bot
    
    @app_commands.command(name="profile", description="View your or another user's profile")
    @app_commands.describe(user="User to view profile of (default: yourself)")
    async def profile(self, interaction: discord.Interaction, user: Optional[discord.User] = None):
        """Display user profile with stats"""
        target = user or interaction.user
        db_user = await self.bot.db.get_user(target.id)
        
        if not db_user:
            if user:
                await interaction.response.send_message(f"{target.mention} hasn't caught anything yet!", ephemeral=True)
            else:
                await interaction.response.send_message("You haven't caught anything yet! Use `/catch` when something spawns!", ephemeral=True)
            return
        
        # Get stats
        total_items = await self.bot.db.fetchval(
            "SELECT COUNT(*) FROM item_instances WHERE owner_id = $1",
            db_user['id']
        )
        
        unique_items = await self.bot.db.fetchval(
            "SELECT COUNT(DISTINCT item_id) FROM item_instances WHERE owner_id = $1",
            db_user['id']
        )
        
        variants = await self.bot.db.fetchrow(
            """SELECT 
                COUNT(*) FILTER (WHERE variant = 'shiny') as shiny_count,
                COUNT(*) FILTER (WHERE variant = 'mythical') as mythical_count
               FROM item_instances WHERE owner_id = $1""",
            db_user['id']
        )
        
        # Calculate rarity from points
        from ..utils import calculate_rarity_from_points
        rank = calculate_rarity_from_points(db_user['global_points'], self.bot.config)
        
        embed = discord.Embed(
            title=f"📊 {target.display_name}'s Profile",
            color=0x9b59b6
        )
        
        embed.set_thumbnail(url=target.display_avatar.url)
        
        embed.add_field(name="Points", value=f"**{db_user['global_points']}**", inline=True)
        embed.add_field(name="Rank", value=f"**{rank}**", inline=True)
        embed.add_field(name="Total Catches", value=f"**{db_user['total_catches']}**", inline=True)
        
        embed.add_field(name="Total Items", value=f"**{total_items}**", inline=True)
        embed.add_field(name="Unique Items", value=f"**{unique_items}**", inline=True)
        embed.add_field(name="Completion", value=f"**{(unique_items / max(1, unique_items) * 100):.1f}%**", inline=True)
        
        if variants:
            embed.add_field(name="✨ Shinies", value=str(variants['shiny_count'] or 0), inline=True)
            embed.add_field(name="🔥 Mythicals", value=str(variants['mythical_count'] or 0), inline=True)
        
        embed.set_footer(text=f"Member since {db_user['created_at'].strftime('%B %d, %Y')}")
        
        await interaction.response.send_message(embed=embed)
    
    @app_commands.command(name="leaderboard", description="View top players by points or catches")
    @app_commands.describe(sort_by="Sort by points or catches")
    @app_commands.choices(sort_by=[
        app_commands.Choice(name="Points", value="points"),
        app_commands.Choice(name="Catches", value="catches")
    ])
    async def leaderboard(self, interaction: discord.Interaction, sort_by: str = "points"):
        """Display leaderboard"""
        if sort_by == "points":
            users = await self.bot.db.fetch(
                "SELECT discord_id, username, global_points FROM users ORDER BY global_points DESC LIMIT 10"
            )
            title = "🏆 Points Leaderboard"
            value_field = "global_points"
        else:
            users = await self.bot.db.fetch(
                "SELECT discord_id, username, total_catches FROM users ORDER BY total_catches DESC LIMIT 10"
            )
            title = "🎣 Catches Leaderboard"
            value_field = "total_catches"
        
        embed = discord.Embed(title=title, color=0xf1c40f)
        
        if not users:
            embed.description = "No users yet!"
        else:
            for i, user in enumerate(users, 1):
                medal = ["🥇", "🥈", "🥉"][i-1] if i <= 3 else f"{i}."
                embed.add_field(
                    name=f"{medal} {user['username']}",
                    value=f"**{user[value_field]}** { 'points' if sort_by == 'points' else 'catches'}",
                    inline=False
                )
        
        await interaction.response.send_message(embed=embed)
    
    @app_commands.command(name="flex", description="Show off a random item from your collection")
    async def flex(self, interaction: discord.Interaction):
        """Display a random item from user's inventory"""
        db_user = await self.bot.db.get_user(interaction.user.id)
        
        if not db_user:
            await interaction.response.send_message("You haven't caught anything yet!", ephemeral=True)
            return
        
        # Get random item
        item = await self.bot.db.fetchrow(
            """SELECT ii.*, i.display_name, i.base_rarity, i.display_image_url
               FROM item_instances ii
               JOIN items i ON ii.item_id = i.id
               WHERE ii.owner_id = $1
               ORDER BY RANDOM()
               LIMIT 1""",
            db_user['id']
        )
        
        if not item:
            await interaction.response.send_message("You have no items to flex!", ephemeral=True)
            return
        
        color = self.bot.config['rarity']['tiers'].get(item['base_rarity'], {}).get('color', 0x95a5a6)
        
        embed = discord.Embed(
            title=f"✨ {interaction.user.display_name} is flexing! ✨",
            description=f"**#{item['instance_number']} {item['display_name']}**",
            color=color
        )
        
        if item['variant'] != 'normal':
            embed.description += f"\n✨ **{item['variant'].upper()} VARIANT!** ✨"
        
        if item['display_image_url']:
            embed.set_image(url=item['display_image_url'])
        
        embed.set_footer(text=f"Rarity: {item['base_rarity']}")
        
        await interaction.response.send_message(embed=embed)
    
    @app_commands.command(name="compare", description="Compare your collection with another user")
    @app_commands.describe(user="User to compare with")
    async def compare(self, interaction: discord.Interaction, user: discord.User):
        """Compare collections between two users"""
        if user.id == interaction.user.id:
            await interaction.response.send_message("You can't compare yourself to yourself!", ephemeral=True)
            return
        
        user1 = await self.bot.db.get_user(interaction.user.id)
        user2 = await self.bot.db.get_user(user.id)
        
        if not user1 or not user2:
            await interaction.response.send_message("One or both users have no items!", ephemeral=True)
            return
        
        # Get counts
        user1_count = await self.bot.db.fetchval(
            "SELECT COUNT(*) FROM item_instances WHERE owner_id = $1",
            user1['id']
        )
        user2_count = await self.bot.db.fetchval(
            "SELECT COUNT(*) FROM item_instances WHERE owner_id = $1",
            user2['id']
        )
        
        # Get unique item counts
        user1_unique = await self.bot.db.fetchval(
            "SELECT COUNT(DISTINCT item_id) FROM item_instances WHERE owner_id = $1",
            user1['id']
        )
        user2_unique = await self.bot.db.fetchval(
            "SELECT COUNT(DISTINCT item_id) FROM item_instances WHERE owner_id = $1",
            user2['id']
        )
        
        embed = discord.Embed(
            title=f"⚔️ Collection Comparison",
            color=0xe67e22
        )
        
        embed.add_field(
            name=interaction.user.display_name,
            value=f"Items: {user1_count}\nUnique: {user1_unique}\nPoints: {user1['global_points']}",
            inline=True
        )
        
        embed.add_field(
            name=user.display_name,
            value=f"Items: {user2_count}\nUnique: {user2_unique}\nPoints: {user2['global_points']}",
            inline=True
        )
        
        # Determine winner
        if user1_count > user2_count:
            winner = interaction.user.display_name
        elif user2_count > user1_count:
            winner = user.display_name
        else:
            winner = "It's a tie!"
        
        embed.set_footer(text=f"Winner: {winner}")
        
        await interaction.response.send_message(embed=embed)
    
    @app_commands.command(name="random", description="View a random item from the entire collection")
    async def random_item(self, interaction: discord.Interaction):
        """Display a random item from the global collection"""
        item = await self.bot.db.fetchrow(
            """SELECT ii.*, i.display_name, i.base_rarity, i.display_image_url,
                      u.discord_id as owner_discord_id, u.username as owner_name
               FROM item_instances ii
               JOIN items i ON ii.item_id = i.id
               LEFT JOIN users u ON ii.owner_id = u.id
               ORDER BY RANDOM()
               LIMIT 1"""
        )
        
        if not item:
            await interaction.response.send_message("No items exist yet!", ephemeral=True)
            return
        
        color = self.bot.config['rarity']['tiers'].get(item['base_rarity'], {}).get('color', 0x95a5a6)
        
        embed = discord.Embed(
            title=f"🎲 Random Item",
            description=f"**#{item['instance_number']} {item['display_name']}**",
            color=color
        )
        
        if item['variant'] != 'normal':
            embed.description += f"\n✨ **{item['variant'].upper()} VARIANT!** ✨"
        
        if item['owner_name']:
            embed.add_field(name="Owner", value=item['owner_name'], inline=True)
        
        embed.add_field(name="Rarity", value=item['base_rarity'], inline=True)
        
        if item['display_image_url']:
            embed.set_image(url=item['display_image_url'])
        
        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(UserCommands(bot))