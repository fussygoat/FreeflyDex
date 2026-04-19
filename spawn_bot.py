import discord
from discord.ext import commands
import random
import asyncio
from datetime import datetime

bot = commands.Bot(command_prefix='!', intents=discord.Intents.all())

# Store active spawns
active_spawns = {}

# List of items that can spawn
items = [
    {"name": "Alex", "type": "Player", "rarity": "Common", "emoji": "👤", "points": 5},
    {"name": "Sky King", "type": "Player", "rarity": "Legendary", "emoji": "👑", "points": 50},
    {"name": "Thunder God", "type": "Team", "rarity": "Epic", "emoji": "⚡", "points": 25},
    {"name": "Shadow Hunter", "type": "Player", "rarity": "Rare", "emoji": "🌙", "points": 15},
    {"name": "Dragon Heart", "type": "Power", "rarity": "Heroic", "emoji": "🐉", "points": 75},
    {"name": "Fussy Goat", "type": "Mythic", "rarity": "Mythic", "emoji": "🐐", "points": 200},
    {"name": "Freefly Core", "type": "Season Ball", "rarity": "Exotic", "emoji": "💎", "points": 500},
]

# User data storage (in memory for now)
user_points = {}
user_inventory = {}

@bot.event
async def on_ready():
    print(f'✅ Freefly Bot is online!')
    print(f'Bot name: {bot.user}')
    print(f'In server: {len(bot.guilds)} servers')
    await bot.change_presence(activity=discord.Game(name="Freefly | /catch"))
    
    # Sync slash commands
    await bot.tree.sync()
    print("✅ Slash commands synced!")

@bot.event
async def on_message(message):
    if message.author.bot:
        return
    
    # 5% chance to spawn on any message
    if random.random() < 0.05:  # 5% spawn chance
        await try_spawn(message.channel, message.guild)
    
    await bot.process_commands(message)

async def try_spawn(channel, guild):
    # Check if there's already an active spawn
    if guild.id in active_spawns:
        return
    
    # Pick random item (weighted by rarity)
    weights = {
        "Common": 50,
        "Rare": 30,
        "Epic": 15,
        "Legendary": 5,
        "Heroic": 2,
        "Mythic": 1,
        "Exotic": 0.5
    }
    
    # Roll for item
    available_items = []
    for item in items:
        weight = weights.get(item["rarity"], 10)
        available_items.extend([item] * int(weight * 10))
    
    item = random.choice(available_items)
    
    # Roll for variant (1/200 for shiny, 1/2000 for mythical)
    variant = "normal"
    variant_display = ""
    
    if random.random() < 0.005:  # 0.5% chance
        variant = "shiny"
        variant_display = "✨ **SHINY** ✨"
    elif random.random() < 0.0005:  # 0.05% chance
        variant = "mythical"
        variant_display = "🔥 **MYTHICAL** 🔥"
    
    # Create spawn embed
    color_map = {
        "Common": 0x95a5a6,
        "Rare": 0x2980b9,
        "Epic": 0x8e44ad,
        "Legendary": 0xf1c40f,
        "Heroic": 0xe67e22,
        "Mythic": 0xe91e63,
        "Exotic": 0x00ffff
    }
    
    embed = discord.Embed(
        title=f"🎣 A wild {item['name']} appears!",
        description=f"**Type:** {item['type']}\n**Rarity:** {item['rarity']} {item['emoji']}\n**Points:** +{item['points']}",
        color=color_map.get(item["rarity"], 0x95a5a6)
    )
    
    if variant_display:
        embed.add_field(name="✨ VARIANT ✨", value=variant_display, inline=False)
    
    embed.set_footer(text="Type /catch <name> to catch it! • Spawns for 60 seconds")
    
    msg = await channel.send(embed=embed)
    
    # Store active spawn
    active_spawns[guild.id] = {
        "channel": channel,
        "message_id": msg.id,
        "item": item,
        "variant": variant,
        "expires_at": datetime.now().timestamp() + 60,
        "caught": False
    }
    
    # Auto despawn after 60 seconds
    await asyncio.sleep(60)
    if guild.id in active_spawns and not active_spawns[guild.id]["caught"]:
        del active_spawns[guild.id]
        await channel.send("💨 The entity disappeared... maybe next time!")

@bot.tree.command(name="catch", description="Catch a spawned entity")
async def catch(interaction: discord.Interaction, name: str):
    guild_id = interaction.guild.id
    
    # Check if something is spawned
    if guild_id not in active_spawns:
        await interaction.response.send_message("❌ Nothing to catch right now! Keep chatting to spawn something!", ephemeral=True)
        return
    
    spawn = active_spawns[guild_id]
    
    # Check if already caught
    if spawn["caught"]:
        await interaction.response.send_message("❌ Someone already caught this!", ephemeral=True)
        return
    
    # Check name match (case insensitive)
    if name.lower() != spawn["item"]["name"].lower():
        await interaction.response.send_message(f"❌ That's not right! Try `/catch {spawn['item']['name']}`", ephemeral=True)
        return
    
    # User caught it!
    spawn["caught"] = True
    
    # Initialize user if new
    if interaction.user.id not in user_points:
        user_points[interaction.user.id] = 0
        user_inventory[interaction.user.id] = []
    
    # Award points
    points_earned = spawn["item"]["points"]
    if spawn["variant"] == "shiny":
        points_earned *= 2
    elif spawn["variant"] == "mythical":
        points_earned *= 5
    
    user_points[interaction.user.id] += points_earned
    
    # Add to inventory
    instance_id = len(user_inventory[interaction.user.id]) + 1
    user_inventory[interaction.user.id].append({
        "id": instance_id,
        "name": spawn["item"]["name"],
        "rarity": spawn["item"]["rarity"],
        "variant": spawn["variant"],
        "points": points_earned
    })
    
    # Create success embed
    embed = discord.Embed(
        title=f"🎣 CAUGHT!",
        description=f"{interaction.user.mention} caught **{spawn['item']['name']}**!",
        color=0x00ff00
    )
    
    if spawn["variant"] == "shiny":
        embed.add_field(name="✨ SHINY VARIANT! ✨", value="Points doubled!", inline=False)
    elif spawn["variant"] == "mythical":
        embed.add_field(name="🔥 MYTHICAL VARIANT! 🔥", value="Points multiplied by 5!", inline=False)
    
    embed.add_field(name="Points Earned", value=f"+{points_earned}", inline=True)
    embed.add_field(name="Total Points", value=str(user_points[interaction.user.id]), inline=True)
    
    # Remove spawn from active
    del active_spawns[guild_id]
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="inventory", description="View your collected items")
async def inventory(interaction: discord.Interaction):
    user_id = interaction.user.id
    
    if user_id not in user_inventory or not user_inventory[user_id]:
        await interaction.response.send_message("Your inventory is empty! Catch some entities first!", ephemeral=True)
        return
    
    items_list = user_inventory[user_id]
    embed = discord.Embed(
        title=f"📦 {interaction.user.name}'s Inventory",
        description=f"Total items: {len(items_list)}",
        color=0x3498db
    )
    
    # Show last 10 items
    for item in items_list[-10:]:
        variant_tag = ""
        if item["variant"] == "shiny":
            variant_tag = "✨ "
        elif item["variant"] == "mythical":
            variant_tag = "🔥 "
        
        embed.add_field(
            name=f"{variant_tag}#{item['id']} - {item['name']}",
            value=f"Rarity: {item['rarity']} | Points: {item['points']}",
            inline=False
        )
    
    embed.set_footer(text=f"Total points: {user_points.get(user_id, 0)}")
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="profile", description="View your player profile")
async def profile(interaction: discord.Interaction):
    user_id = interaction.user.id
    
    points = user_points.get(user_id, 0)
    items = len(user_inventory.get(user_id, []))
    
    # Calculate rank based on points
    if points < 100:
        rank = "Bronze"
        color = 0xcd7f32
    elif points < 500:
        rank = "Silver"
        color = 0xc0c0c0
    elif points < 1000:
        rank = "Gold"
        color = 0xffd700
    elif points < 5000:
        rank = "Platinum"
        color = 0xe5e4e2
    else:
        rank = "Diamond"
        color = 0xb9f2ff
    
    embed = discord.Embed(
        title=f"📊 {interaction.user.name}'s Profile",
        color=color
    )
    embed.set_thumbnail(url=interaction.user.avatar.url)
    embed.add_field(name="Points", value=str(points), inline=True)
    embed.add_field(name="Items Collected", value=str(items), inline=True)
    embed.add_field(name="Rank", value=rank, inline=True)
    
    # Count variants
    shiny_count = sum(1 for i in user_inventory.get(user_id, []) if i["variant"] == "shiny")
    mythical_count = sum(1 for i in user_inventory.get(user_id, []) if i["variant"] == "mythical")
    
    if shiny_count > 0:
        embed.add_field(name="✨ Shinies", value=str(shiny_count), inline=True)
    if mythical_count > 0:
        embed.add_field(name="🔥 Mythicals", value=str(mythical_count), inline=True)
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="leaderboard", description="View top players")
async def leaderboard(interaction: discord.Interaction):
    # Sort users by points
    sorted_users = sorted(user_points.items(), key=lambda x: x[1], reverse=True)[:10]
    
    if not sorted_users:
        await interaction.response.send_message("No players yet!")
        return
    
    embed = discord.Embed(
        title="🏆 Top Players",
        color=0xf1c40f
    )
    
    for i, (user_id, points) in enumerate(sorted_users, 1):
        # Try to get username
        user = await bot.fetch_user(user_id)
        name = user.name if user else f"User {user_id}"
        
        medal = ""
        if i == 1:
            medal = "🥇 "
        elif i == 2:
            medal = "🥈 "
        elif i == 3:
            medal = "🥉 "
        
        embed.add_field(
            name=f"{medal}{i}. {name}",
            value=f"{points} points",
            inline=False
        )
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="flex", description="Show off a random item")
async def flex(interaction: discord.Interaction):
    user_id = interaction.user.id
    
    if user_id not in user_inventory or not user_inventory[user_id]:
        await interaction.response.send_message("You have nothing to flex yet!", ephemeral=True)
        return
    
    # Pick random item from inventory
    item = random.choice(user_inventory[user_id])
    
    variant_text = ""
    if item["variant"] == "shiny":
        variant_text = "✨ SHINY ✨ "
    elif item["variant"] == "mythical":
        variant_text = "🔥 MYTHICAL 🔥 "
    
    embed = discord.Embed(
        title=f"✨ {interaction.user.name} is flexing! ✨",
        description=f"**{variant_text}#{item['id']} {item['name']}**",
        color=0x9b59b6
    )
    embed.add_field(name="Rarity", value=item["rarity"], inline=True)
    embed.add_field(name="Points Value", value=str(item["points"]), inline=True)
    
    await interaction.response.send_message(embed=embed)

# Run the bot
if __name__ == "__main__":
    # IMPORTANT: Replace with your actual token
    BOT_TOKEN = ""
    bot.run(BOT_TOKEN)