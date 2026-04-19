"""Inventory system cog - view and manage collected items"""

import discord
from discord import app_commands
from discord.ext import commands
from typing import Optional

from ..utils import create_pagination_embed

class InventorySystem(commands.Cog):
    """Handles inventory viewing and management"""
    
    def __init__(self, bot):
        self.bot = bot
        self.inventory_views = {}  # user_id -> view
    
    @app_commands.command(name="inventory", description="View your collected entities")
    @app_commands.describe(
        user="User to view inventory of (default: yourself)",
        page="Page number to view"
    )
    async def inventory(self, interaction: discord.Interaction, user: Optional[discord.User] = None, page: int = 1):
        """View inventory with pagination"""
        target_user = user or interaction.user
        
        # Get user from database
        db_user = await self.bot.db.get_user(target_user.id)
        if not db_user:
            await interaction.response.send_message(f"{target_user.mention} hasn't caught anything yet!", ephemeral=True)
            return
        
        # Get inventory items
        offset = (page - 1) * 12
        items = await self.bot.db.get_user_inventory(db_user['id'], limit=12, offset=offset)
        
        if not items and page == 1:
            await interaction.response.send_message(f"{target_user.mention}'s inventory is empty!", ephemeral=True)
            return
        
        total_items = await self.bot.db.fetchval(
            "SELECT COUNT(*) FROM item_instances WHERE owner_id = $1",
            db_user['id']
        )
        
        # Create embed
        embed = discord.Embed(
            title=f"📦 {target_user.display_name}'s Inventory",
            description=f"Total: {total_items} items | Page {page}/{(total_items + 11) // 12}",
            color=0x3498db
        )
        
        for item in items:
            rarity_emoji = {
                'Common': '⚪', 'Uncommon': '🟢', 'Rare': '🔵',
                'Epic': '🟣', 'Legendary': '🟡', 'Heroic': '🟠',
                'Mythic': '💖', 'Exotic': '💎'
            }.get(item['base_rarity'], '⚪')
            
            variant_emoji = '✨ ' if item['variant'] != 'normal' else ''
            favorite = '⭐ ' if item['is_favorited'] else ''
            
            embed.add_field(
                name=f"{favorite}{variant_emoji}#{item['instance_number']} - {item['display_name']}",
                value=f"{rarity_emoji} {item['base_rarity']} • {item['item_type']}",
                inline=False
            )
        
        view = InventoryView(self.bot, db_user['id'], page, total_items)
        await interaction.response.send_message(embed=embed, view=view)
    
    @app_commands.command(name="view", description="View details of a specific item")
    @app_commands.describe(instance_id="The instance number (#123) or item ID")
    async def view_item(self, interaction: discord.Interaction, instance_id: str):
        """View detailed information about an item"""
        # Parse instance number (remove # if present)
        instance_num = instance_id.lstrip('#')
        try:
            instance_num = int(instance_num)
        except ValueError:
            await interaction.response.send_message("❌ Please provide a valid instance number (e.g., 123 or #123)", ephemeral=True)
            return
        
        # Get item instance
        item = await self.bot.db.fetchrow(
            """SELECT ii.*, i.name, i.display_name, i.item_type, i.description,
                      i.base_rarity, i.display_image_url
               FROM item_instances ii
               JOIN items i ON ii.item_id = i.id
               WHERE ii.instance_number = $1""",
            instance_num
        )
        
        if not item:
            await interaction.response.send_message(f"❌ Item #{instance_num} not found!", ephemeral=True)
            return
        
        # Check ownership (but allow viewing anyway)
        owner = None
        if item['owner_id']:
            owner = await self.bot.db.fetchrow("SELECT * FROM users WHERE id = $1", item['owner_id'])
        
        # Create detailed embed
        color = self.bot.config['rarity']['tiers'].get(item['base_rarity'], {}).get('color', 0x95a5a6)
        
        embed = discord.Embed(
            title=f"#{item['instance_number']} - {item['display_name']}",
            description=item['description'] or "No description",
            color=color
        )
        
        embed.add_field(name="Type", value=item['item_type'], inline=True)
        embed.add_field(name="Rarity", value=item['base_rarity'], inline=True)
        embed.add_field(name="Variant", value=item['variant'].capitalize(), inline=True)
        
        if item['points_value']:
            embed.add_field(name="Points Value", value=item['points_value'], inline=True)
        
        if item['tags']:
            embed.add_field(name="Tags", value=", ".join(item['tags']), inline=False)
        
        if owner:
            embed.add_field(name="Owner", value=f"<@{owner['discord_id']}>", inline=True)
        
        embed.add_field(name="Created", value=item['created_at'].strftime('%Y-%m-%d'), inline=True)
        
        if item['last_transferred_at']:
            embed.add_field(name="Last Transfer", value=item['last_transferred_at'].strftime('%Y-%m-%d'), inline=True)
        
        if item['display_image_url']:
            embed.set_thumbnail(url=item['display_image_url'])
        
        embed.set_footer(text=f"Item ID: {item['id']} • Instance #{item['instance_number']}")
        
        # Add buttons if owner is viewing
        view = None
        if owner and owner['discord_id'] == interaction.user.id:
            view = ItemActionsView(item['instance_number'])
        
        await interaction.response.send_message(embed=embed, view=view)
    
    @app_commands.command(name="favorite", description="Favorite or unfavorite an item")
    @app_commands.describe(instance_id="The instance number (#123) of the item")
    async def favorite_item(self, interaction: discord.Interaction, instance_id: str):
        """Toggle favorite status on an item"""
        instance_num = int(instance_id.lstrip('#'))
        
        # Get item
        item = await self.bot.db.fetchrow(
            "SELECT * FROM item_instances WHERE instance_number = $1",
            instance_num
        )
        
        if not item:
            await interaction.response.send_message("❌ Item not found!", ephemeral=True)
            return
        
        # Check ownership
        user = await self.bot.db.get_user(interaction.user.id)
        if not user or item['owner_id'] != user['id']:
            await interaction.response.send_message("❌ You don't own this item!", ephemeral=True)
            return
        
        # Toggle favorite
        new_status = not item['is_favorited']
        await self.bot.db.execute(
            "UPDATE item_instances SET is_favorited = $1 WHERE id = $2",
            new_status, item['id']
        )
        
        status_text = "favorited" if new_status else "unfavorited"
        await interaction.response.send_message(f"⭐ Item #{instance_num} has been {status_text}!", ephemeral=True)

class InventoryView(discord.ui.View):
    """Paginated inventory view with buttons"""
    
    def __init__(self, bot, user_id: int, current_page: int, total_items: int):
        super().__init__(timeout=120)
        self.bot = bot
        self.user_id = user_id
        self.current_page = current_page
        self.total_items = total_items
        self.items_per_page = 12
    
    @discord.ui.button(label="◀ Previous", style=discord.ButtonStyle.secondary)
    async def previous_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page > 1:
            self.current_page -= 1
            await self.update_inventory(interaction)
    
    @discord.ui.button(label="Next ▶", style=discord.ButtonStyle.secondary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        max_page = (self.total_items + self.items_per_page - 1) // self.items_per_page
        if self.current_page < max_page:
            self.current_page += 1
            await self.update_inventory(interaction)
    
    @discord.ui.button(label="🔄 Refresh", style=discord.ButtonStyle.primary)
    async def refresh_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.update_inventory(interaction)
    
    async def update_inventory(self, interaction: discord.Interaction):
        offset = (self.current_page - 1) * self.items_per_page
        items = await self.bot.db.get_user_inventory(self.user_id, limit=self.items_per_page, offset=offset)
        
        embed = discord.Embed(
            title=f"📦 Inventory",
            description=f"Page {self.current_page}/{(self.total_items + self.items_per_page - 1) // self.items_per_page} • {self.total_items} total items",
            color=0x3498db
        )
        
        for item in items:
            rarity_emoji = {
                'Common': '⚪', 'Uncommon': '🟢', 'Rare': '🔵',
                'Epic': '🟣', 'Legendary': '🟡', 'Heroic': '🟠',
                'Mythic': '💖', 'Exotic': '💎'
            }.get(item['base_rarity'], '⚪')
            
            variant_emoji = '✨ ' if item['variant'] != 'normal' else ''
            favorite = '⭐ ' if item['is_favorited'] else ''
            
            embed.add_field(
                name=f"{favorite}{variant_emoji}#{item['instance_number']} - {item['display_name']}",
                value=f"{rarity_emoji} {item['base_rarity']} • {item['item_type']}",
                inline=False
            )
        
        await interaction.response.edit_message(embed=embed, view=self)
    
    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        await self.message.edit(view=self) if hasattr(self, 'message') else None

class ItemActionsView(discord.ui.View):
    """View with item action buttons"""
    
    def __init__(self, instance_number: int):
        super().__init__(timeout=60)
        self.instance_number = instance_number
    
    @discord.ui.button(label="Trade", style=discord.ButtonStyle.primary, emoji="🤝")
    async def trade_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(f"Use `/trade` to trade item #{self.instance_number}", ephemeral=True)
    
    @discord.ui.button(label="Flex", style=discord.ButtonStyle.success, emoji="✨")
    async def flex_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(f"Check out my item #{self.instance_number}!", ephemeral=False)
    
    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        await self.message.edit(view=self) if hasattr(self, 'message') else None

async def setup(bot):
    await bot.add_cog(InventorySystem(bot))