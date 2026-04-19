"""Crafting system cog"""

import discord
from discord import app_commands
from discord.ext import commands

class CraftingSystem(commands.Cog):
    """Handle item crafting"""
    
    def __init__(self, bot):
        self.bot = bot
    
    @app_commands.command(name="craft", description="Craft an item from recipes")
    @app_commands.describe(item="Item to craft", mode="consume or keep (requires duplicates)")
    async def craft(self, interaction: discord.Interaction, item: str, mode: str = "consume"):
        """Craft an item using available ingredients"""
        await interaction.response.defer()
        
        # Find the target item
        target = await self.bot.db.fetchrow(
            "SELECT * FROM items WHERE name ILIKE $1 AND is_craftable = TRUE",
            item
        )
        
        if not target:
            await interaction.followup.send(f"❌ '{item}' is not craftable or doesn't exist!")
            return
        
        # Get recipe
        recipe = await self.bot.db.fetch(
            """SELECT cr.*, i.name, i.display_name
               FROM crafting_recipes cr
               JOIN items i ON cr.ingredient_item_id = i.id
               WHERE cr.result_item_id = $1""",
            target['id']
        )
        
        if not recipe:
            await interaction.followup.send(f"❌ No recipe found for {target['display_name']}!")
            return
        
        # Get user
        user = await self.bot.db.get_user(interaction.user.id)
        if not user:
            await interaction.followup.send("❌ You have no items!")
            return
        
        # Check if user has required ingredients
        has_ingredients = True
        missing = []
        
        for req in recipe:
            count = await self.bot.db.fetchval(
                """SELECT COUNT(*) FROM item_instances 
                   WHERE owner_id = $1 AND item_id = $2""",
                user['id'], req['ingredient_item_id']
            )
            
            if count < req['quantity']:
                has_ingredients = False
                missing.append(f"{req['quantity']}x {req['display_name']} (have {count})")
        
        if not has_ingredients:
            await interaction.followup.send(f"❌ Missing ingredients:\n" + "\n".join(missing))
            return
        
        # Handle keep mode (requires duplicates)
        if mode == "keep":
            # Check if user has extra copies
            for req in recipe:
                count = await self.bot.db.fetchval(
                    "SELECT COUNT(*) FROM item_instances WHERE owner_id = $1 AND item_id = $2",
                    user['id'], req['ingredient_item_id']
                )
                if count <= req['quantity']:
                    await interaction.followup.send(f"❌ Keep mode requires having EXTRA copies beyond the recipe amount!")
                    return
        
        # Consume ingredients
        for req in recipe:
            # Get instances to consume
            instances = await self.bot.db.fetch(
                """SELECT id FROM item_instances 
                   WHERE owner_id = $1 AND item_id = $2 
                   LIMIT $3""",
                user['id'], req['ingredient_item_id'], req['quantity']
            )
            
            for instance in instances:
                if mode == "consume":
                    # Delete the instance (consumed)
                    await self.bot.db.execute(
                        "DELETE FROM item_instances WHERE id = $1",
                        instance['id']
                    )
                else:
                    # Keep mode - just log consumption but keep item?
                    # This would need more complex logic
                    pass
        
        # Create crafted item
        new_instance = await self.bot.db.create_item_instance(
            item_id=target['id'],
            owner_id=user['id'],
            variant='normal'
        )
        
        await interaction.followup.send(
            f"✅ Successfully crafted **{target['display_name']}** (Instance #{new_instance['instance_number']})!"
        )

async def setup(bot):
    await bot.add_cog(CraftingSystem(bot))