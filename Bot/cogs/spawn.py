"""Spawn system cog - handles entity spawning and catching"""

import discord
from discord.ext import commands, tasks
from discord import app_commands
import asyncio
import random
from datetime import datetime, timedelta
import logging

from ..utils import (
    fuzzy_match_name, roll_variant, roll_spawn_item, 
    SpawnRateCalculator, check_cooldown_key
)

logger = logging.getLogger(__name__)

class SpawnSystem(commands.Cog):
    """Handles spawning and catching of entities"""
    
    def __init__(self, bot):
        self.bot = bot
        self.spawn_queue = asyncio.Queue()
        self.processing_spawn = False
        self.activity_meters = {}  # guild_id -> {count, last_message}
        self.rate_calculator = SpawnRateCalculator(bot.config)
        
        # Start background tasks
        self.spawn_processor.start()
        self.activity_decay.start()
    
    def cog_unload(self):
        """Cleanup tasks on unload"""
        self.spawn_processor.cancel()
        self.activity_decay.cancel()
    
    @tasks.loop(seconds=5)
    async def activity_decay(self):
        """Decay activity meters over time"""
        now = datetime.now()
        for guild_id in list(self.activity_meters.keys()):
            meter = self.activity_meters[guild_id]
            time_since = (now - meter['last_message']).total_seconds() / 60
            if time_since > 5:  # Reset after 5 minutes of inactivity
                self.activity_meters[guild_id] = {'count': 0, 'last_message': now}
    
    @tasks.loop(seconds=10)
    async def spawn_processor(self):
        """Process queued spawns"""
        if self.processing_spawn:
            return
        
        if self.spawn_queue.empty():
            return
        
        self.processing_spawn = True
        try:
            while not self.spawn_queue.empty():
                spawn_data = await self.spawn_queue.get()
                await self._execute_spawn(spawn_data)
                await asyncio.sleep(self.bot.config['spawn']['multi_spawn_delay_seconds'])
        finally:
            self.processing_spawn = False
    
    async def _execute_spawn(self, spawn_data: dict):
        """Actually spawn an item in a channel"""
        guild_id = spawn_data['guild_id']
        channel_id = spawn_data['channel_id']
        item = spawn_data['item']
        is_event = spawn_data.get('is_event', False)
        
        channel = self.bot.get_channel(channel_id)
        if not channel:
            return
        
        # Check if there's already an active spawn
        existing = await self.bot.db.get_active_spawn(guild_id)
        if existing:
            return
        
        # Roll variant
        variant = roll_variant(self.bot.config)
        
        # Get user ID for "system" (null owner initially)
        # We'll set owner when caught
        
        # Create item instance
        instance = await self.bot.db.create_item_instance(
            item_id=item['id'],
            owner_id=None,  # No owner until caught
            variant=variant
        )
        
        # Create spawn embed
        embed = discord.Embed(
            title=f"A wild {item['display_name']} appears!",
            description=f"**Rarity:** {item['base_rarity']}\n**Type:** {item['item_type']}",
            color=self.bot.config['rarity']['tiers'].get(item['base_rarity'], {}).get('color', 0x95a5a6)
        )
        
        if variant != 'normal':
            embed.description += f"\n✨ **{variant.upper()} VARIANT!** ✨"
        
        if item.get('spawn_image_url'):
            embed.set_image(url=item['spawn_image_url'])
        
        embed.set_footer(text=f"Use /catch <name> to catch! • Spawns for 2 minutes")
        
        # Send spawn message
        message = await channel.send(embed=embed)
        
        # Store active spawn
        await self.bot.db.create_active_spawn(
            guild_id=guild_id,
            channel_id=channel_id,
            instance_id=instance['id'],
            message_id=message.id
        )
        
        # Schedule despawn
        asyncio.create_task(self._despawn_after_delay(guild_id, channel, message.id))
        
        # Schedule hint (after 60 seconds)
        asyncio.create_task(self._send_hint_after_delay(guild_id, channel, instance, item))
        
        logger.info(f"Spawned {item['display_name']} (v:{variant}) in guild {guild_id}")
    
    async def _despawn_after_delay(self, guild_id: int, channel: discord.TextChannel, message_id: int):
        """Despawn after timeout"""
        await asyncio.sleep(self.bot.config['spawn']['despawn_seconds'])
        
        active = await self.bot.db.get_active_spawn(guild_id)
        if active:
            await self.bot.db.delete_active_spawn(guild_id)
            
            try:
                message = await channel.fetch_message(message_id)
                embed = message.embeds[0] if message.embeds else None
                if embed:
                    embed.title = f"{embed.title} (Despawned)"
                    embed.color = 0x95a5a6
                    await message.edit(embed=embed)
            except:
                pass
            
            await channel.send("💨 The entity disappeared... maybe next time!")
    
    async def _send_hint_after_delay(self, guild_id: int, channel: discord.TextChannel, instance: dict, item: dict):
        """Send hint after 60 seconds"""
        await asyncio.sleep(self.bot.config['spawn']['hint_seconds'])
        
        active = await self.bot.db.get_active_spawn(guild_id)
        if active and active['instance_id'] == instance['id']:
            hints = [
                f"Hint: Starts with '{item['name'][0]}'",
                f"Hint: {len(item['name'])} letters long",
                f"Hint: Type: {item['item_type']}",
            ]
            hint = random.choice(hints)
            await channel.send(f"🔍 {hint}")
    
    @app_commands.command(name="catch", description="Catch a spawned entity")
    @app_commands.describe(name="Name of the entity to catch")
    async def catch(self, interaction: discord.Interaction, name: str):
        """Catch a spawned entity"""
        # Check cooldown
        cooldown_key = check_cooldown_key(interaction.user.id, "catch")
        cooldown_exists = await self.bot.redis.get(cooldown_key)
        if cooldown_exists:
            await interaction.response.send_message("⏰ You're on cooldown! Wait a few seconds.", ephemeral=True)
            return
        
        # Get active spawn
        active = await self.bot.db.get_active_spawn(interaction.guild_id)
        if not active:
            await interaction.response.send_message("❌ Nothing to catch right now!", ephemeral=True)
            return
        
        # Check if already caught (owner exists)
        if active['owner_id']:
            await interaction.response.send_message("❌ Someone already caught this!", ephemeral=True)
            return
        
        # Fuzzy match the name
        item_name = active['name']
        if not fuzzy_match_name(name, item_name):
            await interaction.response.send_message(f"❌ That's not right! Try `/catch {item_name}`", ephemeral=True)
            return
        
        # Success! User caught it
        await interaction.response.defer()
        
        # Get or create user
        user = await self.bot.db.create_user(interaction.user.id, interaction.user.name)
        
        # Transfer item to user
        await self.bot.db.transfer_item(active['instance_id'], user['id'], 'catch')
        
        # Award points
        points_earned = random.randint(
            self.bot.config['economy']['catch_points_min'],
            self.bot.config['economy']['catch_points_max']
        )
        new_total = await self.bot.db.add_points(interaction.user.id, points_earned)
        
        # Delete active spawn
        await self.bot.db.delete_active_spawn(interaction.guild_id)
        
        # Set cooldown
        await self.bot.redis.setex(
            cooldown_key,
            self.bot.config['spawn']['catch_cooldown_seconds'],
            "1"
        )
        
        # Create success embed
        embed = discord.Embed(
            title=f"🎣 {interaction.user.name} caught {active['display_name']}!",
            description=f"**#{active['instance_number']}** • {active['display_name']}",
            color=0x00ff00
        )
        
        variant_name = active['variant'].capitalize()
        if active['variant'] != 'normal':
            embed.description += f"\n✨ **{variant_name} Variant!** ✨"
        
        embed.add_field(name="Points Earned", value=f"+{points_earned}", inline=True)
        embed.add_field(name="Total Points", value=str(new_total), inline=True)
        
        if active.get('display_image_url'):
            embed.set_thumbnail(url=active['display_image_url'])
        
        await interaction.followup.send(embed=embed)
        
        # Update activity meter
        if interaction.guild_id in self.activity_meters:
            self.activity_meters[interaction.guild_id]['count'] += 1
            self.activity_meters[interaction.guild_id]['last_message'] = datetime.now()
        
        logger.info(f"{interaction.user} caught {active['display_name']} (#{active['instance_number']})")
    
    async def queue_spawn(self, guild_id: int, channel_id: int, item: dict, is_event: bool = False):
        """Queue an item to spawn"""
        await self.spawn_queue.put({
            'guild_id': guild_id,
            'channel_id': channel_id,
            'item': item,
            'is_event': is_event
        })
    
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        """Track message activity for spawn chances"""
        if message.author.bot:
            return
        
        if not message.guild:
            return
        
        # Update activity meter
        now = datetime.now()
        if message.guild.id not in self.activity_meters:
            self.activity_meters[message.guild.id] = {'count': 0, 'last_message': now}
        
        meter = self.activity_meters[message.guild.id]
        meter['count'] += 1
        meter['last_message'] = now
        
        # Calculate spawn chance
        time_since = 0  # Would need to track properly
        chance = self.rate_calculator.calculate_chance(meter['count'], time_since)
        
        # Roll for spawn
        if random.random() < chance:
            # Check cooldown between spawns
            last_spawn = await self.bot.redis.get(f"last_spawn:{message.guild.id}")
            if last_spawn:
                cooldown = self.bot.config['spawn']['base_cooldown_seconds']
                if (datetime.now() - datetime.fromisoformat(last_spawn)).total_seconds() < cooldown:
                    return
            
            # Get spawn channel
            config = await self.bot.db.get_guild_config(message.guild.id)
            spawn_channel = message.channel
            if config.get('spawn_channel_id'):
                spawn_channel = message.guild.get_channel(config['spawn_channel_id'])
                if not spawn_channel:
                    spawn_channel = message.channel
            
            # Get random item from spawn pool
            items = await self.bot.db.fetch(
                "SELECT * FROM items WHERE is_enabled = TRUE AND spawn_weight > 0"
            )
            
            item = roll_spawn_item(items, self.bot.config)
            if item:
                await self.queue_spawn(message.guild.id, spawn_channel.id, item)
                await self.bot.redis.setex(
                    f"last_spawn:{message.guild.id}",
                    self.bot.config['spawn']['base_cooldown_seconds'],
                    datetime.now().isoformat()
                )
                
                # Reset activity meter slightly
                meter['count'] = max(0, meter['count'] - 10)

async def setup(bot):
    await bot.add_cog(SpawnSystem(bot))