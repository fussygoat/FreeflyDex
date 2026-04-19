"""Trading system cog - P2P item trading"""

import discord
from discord import app_commands
from discord.ext import commands
from typing import Optional, List

class TradingSystem(commands.Cog):
    """Handle player-to-player trading"""
    
    def __init__(self, bot):
        self.bot = bot
        self.active_trades = {}  # trade_id -> TradeSession
    
    @app_commands.command(name="trade", description="Start a trade with another user")
    @app_commands.describe(user="User to trade with")
    async def trade_start(self, interaction: discord.Interaction, user: discord.User):
        """Start a new trade session"""
        if user.id == interaction.user.id:
            await interaction.response.send_message("❌ You can't trade with yourself!", ephemeral=True)
            return
        
        if user.bot:
            await interaction.response.send_message("❌ You can't trade with bots!", ephemeral=True)
            return
        
        # Check for existing trade
        existing = await self.bot.db.fetchrow(
            """SELECT * FROM trades 
               WHERE (initiator_id = $1 AND target_id = $2 OR initiator_id = $2 AND target_id = $1)
               AND status IN ('pending', 'locked', 'confirmed')""",
            interaction.user.id, user.id
        )
        
        if existing:
            await interaction.response.send_message("❌ You already have an active trade with this user!", ephemeral=True)
            return
        
        # Get user IDs
        initiator = await self.bot.db.get_user(interaction.user.id)
        target = await self.bot.db.get_user(user.id)
        
        if not initiator or not target:
            await interaction.response.send_message("❌ One or both users have no inventory!", ephemeral=True)
            return
        
        # Create trade session
        trade = await self.bot.db.fetchrow(
            """INSERT INTO trades (initiator_id, target_id, status)
               VALUES ($1, $2, 'pending')
               RETURNING *""",
            initiator['id'], target['id']
        )
        
        # Create trade view
        view = TradeView(self.bot, trade['id'], initiator['id'], target['id'])
        
        embed = discord.Embed(
            title="🤝 Trade Request",
            description=f"{interaction.user.mention} wants to trade with {user.mention}!",
            color=0x9b59b6
        )
        embed.add_field(name="Status", value="Pending acceptance")
        
        await interaction.response.send_message(embed=embed, view=view)
        self.active_trades[trade['id']] = view

class TradeView(discord.ui.View):
    """Interactive trade interface"""
    
    def __init__(self, bot, trade_id: int, initiator_id: int, target_id: int):
        super().__init__(timeout=300)
        self.bot = bot
        self.trade_id = trade_id
        self.initiator_id = initiator_id
        self.target_id = target_id
        self.initiator_items = []
        self.target_items = []
        self.initiator_locked = False
        self.target_locked = False
    
    @discord.ui.button(label="Accept", style=discord.ButtonStyle.success)
    async def accept_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Check if user is target
        user = await self.bot.db.get_user(interaction.user.id)
        if user['id'] != self.target_id:
            await interaction.response.send_message("❌ This trade isn't for you!", ephemeral=True)
            return
        
        # Update trade status
        await self.bot.db.execute(
            "UPDATE trades SET status = 'confirmed' WHERE id = $1",
            self.trade_id
        )
        
        await interaction.response.edit_message(
            content="Trade accepted! Add items using `/trade add`",
            view=TradeItemView(self.bot, self.trade_id, self.initiator_id, self.target_id)
        )
    
    @discord.ui.button(label="Decline", style=discord.ButtonStyle.danger)
    async def decline_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        user = await self.bot.db.get_user(interaction.user.id)
        if user['id'] != self.target_id:
            await interaction.response.send_message("❌ This trade isn't for you!", ephemeral=True)
            return
        
        await self.bot.db.execute(
            "UPDATE trades SET status = 'cancelled' WHERE id = $1",
            self.trade_id
        )
        
        await interaction.response.edit_message(content="❌ Trade declined.", view=None)
        self.stop()

class TradeItemView(discord.ui.View):
    """View for adding items to trade"""
    
    def __init__(self, bot, trade_id: int, initiator_id: int, target_id: int):
        super().__init__(timeout=300)
        self.bot = bot
        self.trade_id = trade_id
        self.initiator_id = initiator_id
        self.target_id = target_id
    
    @discord.ui.button(label="Add Item", style=discord.ButtonStyle.primary)
    async def add_item(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(
            "To add an item, use: `/trade add <instance_number>`\n"
            "Example: `/trade add 123`",
            ephemeral=True
        )
    
    @discord.ui.button(label="Lock Trade", style=discord.ButtonStyle.success)
    async def lock_trade(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("Trade locked! Waiting for other user...", ephemeral=True)
        # Implementation would update lock status and check if both locked, then complete trade

async def setup(bot):
    await bot.add_cog(TradingSystem(bot))