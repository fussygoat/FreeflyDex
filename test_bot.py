import discord
from discord.ext import commands

# Create bot with simple prefix commands
bot = commands.Bot(command_prefix='!', intents=discord.Intents.all())

@bot.event
async def on_ready():
    print(f'✅ BOT IS ONLINE!')
    print(f'Logged in as: {bot.user}')
    print(f'Connected to: {len(bot.guilds)} servers')
    print(f'Bot is ready to use!')

@bot.command()
async def ping(ctx):
    """Simple ping command to test bot"""
    await ctx.send(f'Pong! {round(bot.latency * 1000)}ms')

@bot.command()
async def hello(ctx):
    """Say hello to the bot"""
    await ctx.send(f'Hello {ctx.author.name}! 👋')

@bot.command()
async def test(ctx):
    """Test if bot is working"""
    await ctx.send('Bot is working perfectly! 🎉')

# IMPORTANT: Replace with your actual bot token
# Get it from: https://discord.com/developers/applications
BOT_TOKEN = ""

# Run the bot
if __name__ == "__main__":
    bot.run(BOT_TOKEN)