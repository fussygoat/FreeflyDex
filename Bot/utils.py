"""Utility functions for the bot"""

import difflib
import random
import re
from typing import List, Optional, Tuple
from datetime import datetime, timedelta
import hashlib

def fuzzy_match_name(input_name: str, target_name: str, threshold: float = 0.8) -> bool:
    """Check if input name fuzzy matches target name"""
    # Normalize
    input_clean = re.sub(r'[^a-z0-9]', '', input_name.lower())
    target_clean = re.sub(r'[^a-z0-9]', '', target_name.lower())
    
    # Exact match
    if input_clean == target_clean:
        return True
    
    # Fuzzy match
    ratio = difflib.SequenceMatcher(None, input_clean, target_clean).ratio()
    return ratio >= threshold

def get_closest_match(input_name: str, candidates: List[str], threshold: float = 0.7) -> Optional[str]:
    """Get closest matching name from candidates"""
    input_clean = re.sub(r'[^a-z0-9]', '', input_name.lower())
    
    matches = []
    for candidate in candidates:
        candidate_clean = re.sub(r'[^a-z0-9]', '', candidate.lower())
        ratio = difflib.SequenceMatcher(None, input_clean, candidate_clean).ratio()
        if ratio >= threshold:
            matches.append((candidate, ratio))
    
    if not matches:
        return None
    
    matches.sort(key=lambda x: x[1], reverse=True)
    return matches[0][0]

def calculate_rarity_from_points(points: int, config: dict) -> str:
    """Calculate rarity tier based on points"""
    tiers = config['rarity']['tiers']
    
    # Special tiers not based on points
    if points is None:
        return 'Common'
    
    for tier_name, tier_config in tiers.items():
        min_points = tier_config.get('min_points')
        if min_points is not None and points >= min_points:
            return tier_name
    
    return 'Common'

def roll_variant(config: dict) -> str:
    """Roll for variant (normal, shiny, mythical)"""
    variants = config['variants']
    total_weight = sum(v['weight'] for v in variants.values())
    
    roll = random.randint(1, total_weight)
    current = 0
    
    for variant_name, variant_config in variants.items():
        current += variant_config['weight']
        if roll <= current:
            return variant_name
    
    return 'normal'

def roll_spawn_item(items: List[dict], config: dict) -> Optional[dict]:
    """Roll a random item from spawn pool based on weights"""
    if not items:
        return None
    
    total_weight = sum(item['spawn_weight'] for item in items)
    if total_weight <= 0:
        return None
    
    roll = random.randint(1, total_weight)
    current = 0
    
    for item in items:
        current += item['spawn_weight']
        if roll <= current:
            return item
    
    return random.choice(items)

def format_timedelta(delta: timedelta) -> str:
    """Format timedelta for display"""
    days = delta.days
    hours = delta.seconds // 3600
    minutes = (delta.seconds % 3600) // 60
    seconds = delta.seconds % 60
    
    parts = []
    if days > 0:
        parts.append(f"{days}d")
    if hours > 0:
        parts.append(f"{hours}h")
    if minutes > 0:
        parts.append(f"{minutes}m")
    if seconds > 0 or not parts:
        parts.append(f"{seconds}s")
    
    return " ".join(parts)

def create_pagination_embed(items: List[dict], page: int, items_per_page: int, title: str) -> Tuple[discord.Embed, int]:
    """Create paginated embed"""
    start = page * items_per_page
    end = start + items_per_page
    page_items = items[start:end]
    
    total_pages = (len(items) + items_per_page - 1) // items_per_page
    
    embed = discord.Embed(
        title=title,
        description=f"Page {page + 1}/{total_pages} • {len(items)} total items",
        color=0x3498db
    )
    
    for item in page_items:
        value = f"#{item.get('instance_number', '?')} • {item.get('display_name', item.get('name', 'Unknown'))}"
        if item.get('variant') != 'normal':
            value = f"✨ {value}"
        embed.add_field(name=item.get('name', 'Item'), value=value, inline=False)
    
    embed.set_footer(text="Use the buttons below to navigate")
    
    return embed, total_pages

def generate_item_id_hash(item_name: str, instance_number: int) -> str:
    """Generate unique hash for item (for external references)"""
    data = f"{item_name}-{instance_number}-{datetime.now().isoformat()}"
    return hashlib.sha256(data.encode()).hexdigest()[:8]

def check_cooldown_key(user_id: int, action: str) -> str:
    """Generate Redis key for cooldown"""
    return f"cooldown:{user_id}:{action}"

class SpawnRateCalculator:
    """Calculate dynamic spawn rates based on activity"""
    
    def __init__(self, config: dict):
        self.config = config['spawn']['activity']
        self.base_chance = self.config['base_chance']
        self.max_chance = self.config['max_chance']
        self.decay_rate = self.config['decay_rate']
        self.min_messages = self.config['min_messages']
    
    def calculate_chance(self, message_count: int, time_since_last_activity: float) -> float:
        """Calculate spawn chance based on activity"""
        # Factor for message volume
        volume_factor = min(1.0, message_count / self.min_messages)
        
        # Factor for recency (decay over time in minutes)
        recency_factor = max(0, 1 - (time_since_last_activity * self.decay_rate))
        
        # Combined chance
        chance = self.base_chance + (volume_factor * recency_factor * 0.1)
        
        return min(self.max_chance, chance)