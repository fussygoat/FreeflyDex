"""Data models for the bot"""

from dataclasses import dataclass
from typing import Optional, List, Dict, Any
from datetime import datetime
import discord

@dataclass
class User:
    """User model"""
    id: int
    discord_id: int
    username: str
    global_points: int
    total_catches: int
    created_at: datetime
    last_active: datetime
    is_banned_from_spawns: bool
    staff_role: Optional[str]
    
    @property
    def is_admin(self) -> bool:
        return self.staff_role in ['admin', 'owner']
    
    @property
    def is_owner(self) -> bool:
        return self.staff_role == 'owner'

@dataclass
class Item:
    """Item template model"""
    id: int
    name: str
    display_name: str
    item_type: str
    description: Optional[str]
    base_rarity: str
    spawn_weight: int
    is_craftable: bool
    is_enabled: bool
    min_points: int
    current_version: int
    display_image_url: Optional[str]
    spawn_image_url: Optional[str]
    metadata: Dict[str, Any]
    
    def get_embed_color(self, rarity_config: dict) -> int:
        """Get embed color based on rarity"""
        return rarity_config.get(self.base_rarity, {}).get('color', 0x95a5a6)

@dataclass
class ItemInstance:
    """Item instance model (actual collectible)"""
    id: int
    instance_number: int
    item_id: int
    owner_id: Optional[int]
    variant: str
    points_value: int
    tags: List[str]
    is_favorited: bool
    created_at: datetime
    last_transferred_at: Optional[datetime]
    metadata: Dict[str, Any]
    # Joined fields
    name: Optional[str] = None
    display_name: Optional[str] = None
    item_type: Optional[str] = None
    base_rarity: Optional[str] = None
    
    @property
    def display_name_with_variant(self) -> str:
        """Get display name with variant prefix"""
        variant_emoji = {
            'shiny': '✨',
            'mythical': '🔥',
            'normal': ''
        }.get(self.variant, '')
        
        return f"{variant_emoji} {self.display_name or self.name}".strip()
    
    def get_rarity_emoji(self) -> str:
        """Get emoji for rarity tier"""
        emojis = {
            'Common': '⚪',
            'Uncommon': '🟢',
            'Rare': '🔵',
            'Epic': '🟣',
            'Legendary': '🟡',
            'Heroic': '🟠',
            'Mythic': '💖',
            'Exotic': '💎'
        }
        return emojis.get(self.base_rarity or 'Common', '⚪')
    
    def to_embed(self, config: dict) -> discord.Embed:
        """Convert to Discord embed"""
        color = config['rarity']['tiers'].get(self.base_rarity or 'Common', {}).get('color', 0x95a5a6)
        
        embed = discord.Embed(
            title=f"#{self.instance_number} - {self.display_name_with_variant}",
            description=self.metadata.get('description', 'No description'),
            color=color
        )
        
        embed.add_field(name="Type", value=self.item_type or 'Unknown', inline=True)
        embed.add_field(name="Rarity", value=self.base_rarity or 'Unknown', inline=True)
        embed.add_field(name="Variant", value=self.variant.capitalize(), inline=True)
        
        if self.points_value:
            embed.add_field(name="Points", value=self.points_value, inline=True)
        
        if self.tags:
            embed.add_field(name="Tags", value=", ".join(self.tags), inline=False)
        
        embed.set_footer(text=f"ID: {self.id} • Created: {self.created_at.strftime('%Y-%m-%d')}")
        
        return embed

@dataclass
class Trade:
    """Trade session model"""
    id: int
    initiator_id: int
    target_id: int
    status: str  # pending, locked, confirmed, completed, cancelled
    created_at: datetime
    confirmed_at: Optional[datetime]
    completed_at: Optional[datetime]
    
    @property
    def is_active(self) -> bool:
        return self.status in ['pending', 'locked', 'confirmed']

@dataclass
class CraftingRecipe:
    """Crafting recipe model"""
    result_item_id: int
    ingredient_item_id: int
    quantity: int
    consume_ingredients: bool

@dataclass
class Collection:
    """Collection model"""
    id: int
    name: str
    description: Optional[str]
    required_tags: List[str]
    reward_points: int
    
    def check_completion(self, user_tags: set) -> bool:
        """Check if user has all required tags"""
        return set(self.required_tags).issubset(user_tags)