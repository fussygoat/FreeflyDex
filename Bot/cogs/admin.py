"""Admin commands for bot management"""

import discord
from discord import app_commands
from discord.ext import commands
from typing import Optional, List

class AdminCommands(commands.Cog):
    """Admin-only commands for managing the bot"""
    
    def __init__(self, bot):
        self.bot = bot
    
    def is_admin(self, interaction: discord.Interaction) -> bool:
        """Check if user is bot admin (from config or role)"""
        config = self.bot.config.get('bot', {})
        if interaction.user.id in config.get('admins', []):
            return True
        if interaction.guild:
            role_id = config.get('admin_role_id')
            if role_id:
                member = interaction.guild.get_member(interaction.user.id)
                if member and any(role.id == role_id for role in member.roles):
                    return True
        return False
    
    def is_owner(self, interaction: discord.Interaction) -> bool:
        """Check if user is bot owner (from config)"""
        return interaction.user.id in self.bot.config.get('bot', {}).get('owners', [])
    
    @app_commands.command(name="spawn", description="[Admin] Force spawn an item")
    @app_commands.describe(item_name="Name of item to spawn", channel="Channel to spawn in (optional)")
    async def admin_spawn(self, interaction: discord.Interaction, item_name: str, channel: Optional[discord.TextChannel] = None):
        """Force spawn a specific item (admin only)"""
        if not self.is_admin(interaction):
            await interaction.response.send_message("❌ Admin permission required!", ephemeral=True)
            return
        
        await interaction.response.defer(ephemeral=True)
        
        # Find item
        item = await self.bot.db.fetchrow(
            "SELECT * FROM items WHERE name ILIKE $1 OR display_name ILIKE $1",
            item_name
        )
        
        if not item:
            await interaction.followup.send(f"❌ Item '{item_name}' not found!", ephemeral=True)
            return
        
        target_channel = channel or interaction.channel
        
        # Get spawn cog
        spawn_cog = self.bot.get_cog('SpawnSystem')
        if spawn_cog:
            await spawn_cog.queue_spawn(interaction.guild_id, target_channel.id, item)
            await interaction.followup.send(f"✅ Spawning {item['display_name']} in {target_channel.mention}!", ephemeral=True)
        else:
            await interaction.followup.send("❌ Spawn system not available!", ephemeral=True)
    
    @app_commands.command(name="setspawnchannel", description="[Admin] Set channel for automatic spawns")
    @app_commands.describe(channel="Channel to set as spawn channel (leave empty to clear)")
    async def set_spawn_channel(self, interaction: discord.Interaction, channel: Optional[discord.TextChannel] = None):
        """Set the channel where items will automatically spawn"""
        if not self.is_admin(interaction):
            await interaction.response.send_message("❌ Admin permission required!", ephemeral=True)
            return
        
        channel_id = channel.id if channel else None
        await self.bot.db.update_guild_config(interaction.guild_id, spawn_channel_id=channel_id)
        
        if channel:
            await interaction.response.send_message(f"✅ Spawn channel set to {channel.mention}!", ephemeral=True)
        else:
            await interaction.response.send_message("✅ Spawn channel cleared! Items will spawn in random channels.", ephemeral=True)
    
    @app_commands.command(name="createitem", description="[Admin] Create a new item")
    @app_commands.describe(item_type="Type of item", rarity="Rarity tier")
    @app_commands.choices(rarity=[
        app_commands.Choice(name="Common", value="Common"),
        app_commands.Choice(name="Rare", value="Rare"),
        app_commands.Choice(name="Very Rare", value="Very Rare"),
        app_commands.Choice(name="Epic", value="Epic"),
        app_commands.Choice(name="Legendary", value="Legendary"),
        app_commands.Choice(name="Heroic", value="Heroic"),
        app_commands.Choice(name="Mythic", value="Mythic"),
        app_commands.Choice(name="Exotic", value="Exotic"),
    ])
    async def create_item(self, interaction: discord.Interaction, 
                          name: str, display_name: str, item_type: str,
                          rarity: str):
        """Create a new item template"""
        if not self.is_admin(interaction):
            await interaction.response.send_message("❌ Admin permission required!", ephemeral=True)
            return
        
        # Validate rarity
        if rarity not in self.bot.config['rarity']['tiers']:
            await interaction.response.send_message(f"❌ Invalid rarity! Choose from: {', '.join(self.bot.config['rarity']['tiers'].keys())}", ephemeral=True)
            return
        
        if rarity in ['Mythic', 'Exotic']:
            if not self.is_owner(interaction):
                await interaction.response.send_message("❌ Only the bot owner can create Mythic or Exotic items!", ephemeral=True)
                return
        
        # Get spawn weight from rarity config
        spawn_weight = self.bot.config['rarity']['tiers'][rarity]['weight']

        # Get and set next available ID
        next_id = await self.bot.db.fetchval("SELECT COALESCE(MAX(id), 0) + 1 FROM items")
        await self.bot.db.execute(
            "INSERT INTO items (id, name, display_name, item_type, base_rarity, spawn_weight) VALUES (?, ?, ?, ?, ?, ?)",
            next_id, name, display_name, item_type, rarity, spawn_weight
        )
        item = await self.bot.db.fetchrow("SELECT * FROM items WHERE id = ?", next_id)
        
        try:
            item = await self.bot.db.fetchrow(
                """INSERT INTO items (name, display_name, item_type, base_rarity, spawn_weight)
                   VALUES ($1, $2, $3, $4, $5)
                   RETURNING *""",
                name, display_name, item_type, rarity, spawn_weight
            )
            
            embed = discord.Embed(
                title="✅ Item Created",
                description=f"**{display_name}** has been added to the game!",
                color=0x00ff00
            )
            embed.add_field(name="ID", value=item[0], inline=True)
            embed.add_field(name="Name", value=name, inline=True)
            embed.add_field(name="Type", value=item_type, inline=True)
            embed.add_field(name="Rarity", value=rarity, inline=True)
            embed.add_field(name="Spawn Weight", value=spawn_weight, inline=True)
            
            await interaction.response.send_message(embed=embed)
        except Exception as e:
            await interaction.response.send_message(f"❌ Error creating item: {e}", ephemeral=True)
    
    @app_commands.command(name="edititem", description="[Admin] Edit an existing item")
    async def edit_item(self, interaction: discord.Interaction,
                        item_id: int, field: str, value: str):
        """Edit an item's properties"""
        if not self.is_admin(interaction):
            await interaction.response.send_message("❌ Admin permission required!", ephemeral=True)
            return
        
        valid_fields = ['name', 'display_name', 'description', 'base_rarity', 'is_enabled']
        
        if field not in valid_fields:
            await interaction.response.send_message(f"❌ Invalid field! Valid: {', '.join(valid_fields)}", ephemeral=True)
            return
        
        # Convert value types
        if field == 'is_enabled':
            value = value.lower() == 'true'
        
        try:
            await self.bot.db.execute(
                f"UPDATE items SET {field} = $1 WHERE id = $2",
                value, item_id
            )
            await interaction.response.send_message(f"✅ Updated {field} for item {item_id} to `{value}`!", ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(f"❌ Error: {e}", ephemeral=True)
    
    @app_commands.command(name="givepoints", description="[Admin] Give points to a user")
    async def give_points(self, interaction: discord.Interaction, user: discord.User, points: int):
        """Add points to a user"""
        if not self.is_admin(interaction):
            await interaction.response.send_message("❌ Admin permission required!", ephemeral=True)
            return
        
        new_total = await self.bot.db.add_points(user.id, points)
        await interaction.response.send_message(f"✅ Added {points} points to {user.mention}! New total: {new_total}")
    
    @app_commands.command(name="resetinventory", description="[Admin] Reset a user's inventory")
    async def reset_inventory(self, interaction: discord.Interaction, user: discord.User):
        """Completely reset a user's inventory (dangerous)"""
        if not self.is_admin(interaction):
            await interaction.response.send_message("❌ Admin permission required!", ephemeral=True)
            return
        
        # Confirm action
        await interaction.response.send_message(
            f"⚠️ **WARNING:** This will delete ALL items owned by {user.mention}. This cannot be undone!\n"
            f"Type `CONFIRM` to proceed. You have 30 seconds.",
            ephemeral=True
        )
        
        def check(m):
            return m.author == interaction.user and m.content == "CONFIRM" and m.channel == interaction.channel
        
        try:
            await self.bot.wait_for('message', timeout=30.0, check=check)
            
            db_user = await self.bot.db.get_user(user.id)
            if db_user:
                await self.bot.db.execute(
                    "DELETE FROM item_instances WHERE owner_id = $1",
                    db_user['id']
                )
                await self.bot.db.execute(
                    "UPDATE users SET global_points = 0, total_catches = 0 WHERE id = $1",
                    db_user['id']
                )
            
            await interaction.followup.send(f"✅ Reset inventory for {user.mention}!", ephemeral=True)
        except asyncio.TimeoutError:
            await interaction.followup.send("❌ Cancelled - no confirmation received.", ephemeral=True)
    
    @app_commands.command(name="setcraftable", description="[Admin] Make an item craftable")
    @app_commands.describe(item_name="Item to make craftable", craftable="True/False")
    async def set_craftable(self, interaction: discord.Interaction, item_name: str, craftable: bool):
        """Toggle whether an item can be crafted"""
        if not self.is_admin(interaction):
            await interaction.response.send_message("❌ Admin permission required!", ephemeral=True)
            return
        
        item = await self.bot.db.fetchrow(
            "UPDATE items SET is_craftable = $1 WHERE name ILIKE $2 RETURNING *",
            craftable, item_name
        )
        
        if item:
            status = "now craftable" if craftable else "no longer craftable"
            await interaction.response.send_message(f"✅ {item['display_name']} is {status}!")
        else:
            await interaction.response.send_message(f"❌ Item '{item_name}' not found!", ephemeral=True)
    
    @app_commands.command(name="addrecipe", description="[Admin] Add a crafting recipe")
    @app_commands.describe(result_item="What you get", ingredient_item="What you need", quantity="How many ingredients needed")
    async def add_recipe(self, interaction: discord.Interaction, result_item: str, ingredient_item: str, quantity: int = 1):
        """Add a crafting recipe"""
        if not self.is_admin(interaction):
            await interaction.response.send_message("❌ Admin permission required!", ephemeral=True)
            return
        
        result = await self.bot.db.fetchrow("SELECT * FROM items WHERE name ILIKE $1", result_item)
        ingredient = await self.bot.db.fetchrow("SELECT * FROM items WHERE name ILIKE $1", ingredient_item)
        
        if not result or not ingredient:
            await interaction.response.send_message("❌ One or both items not found!", ephemeral=True)
            return
        
        try:
            await self.bot.db.execute(
                """INSERT INTO crafting_recipes (result_item_id, ingredient_item_id, quantity)
                   VALUES ($1, $2, $3)
                   ON CONFLICT (result_item_id, ingredient_item_id) DO UPDATE SET quantity = $3""",
                result['id'], ingredient['id'], quantity
            )
            
            await interaction.response.send_message(
                f"✅ Recipe added: {quantity}x {ingredient['display_name']} → {result['display_name']}"
            )
        except Exception as e:
            await interaction.response.send_message(f"❌ Error: {e}", ephemeral=True)
    
    @app_commands.command(name="event", description="[Admin] Start or stop a special event")
    @app_commands.describe(action="start or stop", boost_rarity="Rarity tier to boost", duration_minutes="How long the event lasts")
    async def event_control(self, interaction: discord.Interaction, 
                            action: str, 
                            boost_rarity: Optional[str] = None,
                            duration_minutes: int = 60):
        """Control special events"""
        if not self.is_admin(interaction):
            await interaction.response.send_message("❌ Admin permission required!", ephemeral=True)
            return
        
        if action.lower() == "start":
            end_time = datetime.now() + timedelta(minutes=duration_minutes)
            
            await self.bot.db.update_guild_config(
                interaction.guild_id,
                event_active=True,
                event_boost_rarity=boost_rarity,
                event_end_time=end_time
            )
            
            embed = discord.Embed(
                title="🎉 EVENT STARTED! 🎉",
                description=f"Special spawn event active for {duration_minutes} minutes!",
                color=0xff0000
            )
            if boost_rarity:
                embed.add_field(name="Boost", value=f"{boost_rarity} items are more common!")
            
            await interaction.response.send_message(embed=embed)
        else:
            await self.bot.db.update_guild_config(
                interaction.guild_id,
                event_active=False,
                event_boost_rarity=None,
                event_end_time=None
            )
            await interaction.response.send_message("✅ Event ended!")
    
    @app_commands.command(name="logs", description="[Admin] View recent logs")
    @app_commands.describe(log_type="Type of logs to view (spawns, trades, admin)")
    async def view_logs(self, interaction: discord.Interaction, log_type: str = "spawns"):
        """View recent bot logs"""
        if not self.is_admin(interaction):
            await interaction.response.send_message("❌ Admin permission required!", ephemeral=True)
            return
        
        # This would typically fetch from a log database table
        # For now, show a placeholder
        embed = discord.Embed(
            title=f"📋 {log_type.capitalize()} Logs",
            description="Log viewing feature coming soon!\nCheck the freefly.log file for detailed logs.",
            color=0x3498db
        )
        
        await interaction.response.send_message(embed=embed, ephemeral=True)
    
    @app_commands.command(name="debug", description="[Admin] Debug commands for testing")
    async def debug_command(self, interaction: discord.Interaction, action: str):
        """Debug commands for testing"""
        if not self.is_owner(interaction) and not self.bot.config['debug']['enabled']:
            await interaction.response.send_message("❌ Debug mode disabled!", ephemeral=True)
            return
        
        if action == "stats":
            # Get database stats
            total_items = await self.bot.db.fetchval("SELECT COUNT(*) FROM item_instances")
            total_users = await self.bot.db.fetchval("SELECT COUNT(*) FROM users")
            total_guilds = len(self.bot.guilds)
            
            embed = discord.Embed(title="📊 Bot Statistics", color=0x00ff00)
            embed.add_field(name="Total Items", value=str(total_items), inline=True)
            embed.add_field(name="Total Users", value=str(total_users), inline=True)
            embed.add_field(name="Total Guilds", value=str(total_guilds), inline=True)
            embed.add_field(name="Active Spawns", value=str(len(self.bot.get_cog('SpawnSystem').spawn_queue._queue) if self.bot.get_cog('SpawnSystem') else 0), inline=True)
            
            await interaction.response.send_message(embed=embed, ephemeral=True)
        else:
            await interaction.response.send_message(f"Unknown debug action: {action}", ephemeral=True)
    
    @app_commands.command(name="resetdb", description="[Owner] Reset database completely")
    async def reset_db(self, interaction: discord.Interaction):
        import os
        from pathlib import Path
        
        await self.bot.db.close()
        
        db_path = Path(__file__).parent.parent.parent / "freefly.db"
        if db_path.exists():
            os.remove(db_path)
            await interaction.response.send_message("✅ Database deleted! Stop and restart the bot - IDs will reset to 1.", ephemeral=True)
        else:
            await interaction.response.send_message("❌ No database found!", ephemeral=True)

async def setup(bot):
    await bot.add_cog(AdminCommands(bot))