-- PostgreSQL initialization script
-- Run this once to set up the database

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Users table
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    discord_id BIGINT UNIQUE NOT NULL,
    username VARCHAR(100) NOT NULL,
    global_points INTEGER DEFAULT 0,
    total_catches INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_banned_from_spawns BOOLEAN DEFAULT FALSE,
    staff_role VARCHAR(50) DEFAULT NULL  -- 'admin', 'mod', 'owner'
);

-- Items (template definitions)
CREATE TABLE IF NOT EXISTS items (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    display_name VARCHAR(100) NOT NULL,
    item_type VARCHAR(50) NOT NULL,
    description TEXT,
    base_rarity VARCHAR(50) NOT NULL,  -- Common, Uncommon, etc.
    spawn_weight INTEGER DEFAULT 100,
    is_craftable BOOLEAN DEFAULT FALSE,
    is_enabled BOOLEAN DEFAULT TRUE,
    min_points INTEGER DEFAULT 0,
    current_version INTEGER DEFAULT 1,
    display_image_url TEXT,
    spawn_image_url TEXT,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Item instances (actual collectibles)
CREATE TABLE IF NOT EXISTS item_instances (
    id SERIAL PRIMARY KEY,
    instance_number BIGINT NOT NULL,  -- global #1, #2, etc.
    item_id INTEGER REFERENCES items(id) ON DELETE CASCADE,
    owner_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    variant VARCHAR(20) DEFAULT 'normal',  -- normal, shiny, mythical
    points_value INTEGER DEFAULT 0,
    tags TEXT[] DEFAULT '{}',
    is_favorited BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_transferred_at TIMESTAMP,
    metadata JSONB DEFAULT '{}'::jsonb,
    UNIQUE(instance_number)
);

-- Ownership history
CREATE TABLE IF NOT EXISTS ownership_history (
    id SERIAL PRIMARY KEY,
    instance_id INTEGER REFERENCES item_instances(id) ON DELETE CASCADE,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    action VARCHAR(20),  -- 'catch', 'trade_send', 'trade_receive', 'craft_consume', 'admin'
    trade_id INTEGER,  -- reference to trades table
    transferred_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Crafting recipes
CREATE TABLE IF NOT EXISTS crafting_recipes (
    id SERIAL PRIMARY KEY,
    result_item_id INTEGER REFERENCES items(id) ON DELETE CASCADE,
    ingredient_item_id INTEGER REFERENCES items(id) ON DELETE CASCADE,
    quantity INTEGER DEFAULT 1,
    consume_ingredients BOOLEAN DEFAULT TRUE,
    UNIQUE(result_item_id, ingredient_item_id)
);

-- Trade sessions
CREATE TABLE IF NOT EXISTS trades (
    id SERIAL PRIMARY KEY,
    initiator_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    target_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    status VARCHAR(20) DEFAULT 'pending',  -- pending, locked, confirmed, completed, cancelled
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    confirmed_at TIMESTAMP,
    completed_at TIMESTAMP
);

-- Trade items
CREATE TABLE IF NOT EXISTS trade_items (
    id SERIAL PRIMARY KEY,
    trade_id INTEGER REFERENCES trades(id) ON DELETE CASCADE,
    instance_id INTEGER REFERENCES item_instances(id) ON DELETE CASCADE,
    user_side VARCHAR(10)  -- 'initiator' or 'target'
);

-- Spawn sessions (active spawns)
CREATE TABLE IF NOT EXISTS active_spawns (
    id SERIAL PRIMARY KEY,
    guild_id BIGINT NOT NULL,
    channel_id BIGINT NOT NULL,
    message_id BIGINT,
    instance_id INTEGER REFERENCES item_instances(id) ON DELETE CASCADE,
    spawned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    hint_shown BOOLEAN DEFAULT FALSE,
    is_event_spawn BOOLEAN DEFAULT FALSE
);

-- Guild configurations
CREATE TABLE IF NOT EXISTS guild_configs (
    guild_id BIGINT PRIMARY KEY,
    spawn_channel_id BIGINT,
    spawn_rate_multiplier FLOAT DEFAULT 1.0,
    activity_meter FLOAT DEFAULT 0.0,
    last_activity TIMESTAMP,
    event_active BOOLEAN DEFAULT FALSE,
    event_boost_rarity VARCHAR(50),
    event_filter_tags TEXT[],
    event_end_time TIMESTAMP,
    config JSONB DEFAULT '{}'::jsonb
);

-- User cooldowns
CREATE TABLE IF NOT EXISTS cooldowns (
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    action VARCHAR(50),
    expires_at TIMESTAMP,
    PRIMARY KEY (user_id, action)
);

-- Collections (dynamic based on tags)
CREATE TABLE IF NOT EXISTS collections (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    description TEXT,
    required_tags TEXT[],
    reward_points INTEGER DEFAULT 0,
    created_by INTEGER REFERENCES users(id)
);

-- User collection progress
CREATE TABLE IF NOT EXISTS collection_progress (
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    collection_id INTEGER REFERENCES collections(id) ON DELETE CASCADE,
    completed BOOLEAN DEFAULT FALSE,
    completed_at TIMESTAMP,
    PRIMARY KEY (user_id, collection_id)
);

-- Create indexes for performance
CREATE INDEX idx_item_instances_owner ON item_instances(owner_id);
CREATE INDEX idx_item_instances_item ON item_instances(item_id);
CREATE INDEX idx_active_spawns_guild ON active_spawns(guild_id);
CREATE INDEX idx_trades_status ON trades(status);
CREATE INDEX idx_ownership_history_instance ON ownership_history(instance_id);
CREATE INDEX idx_cooldowns_user ON cooldowns(user_id, action);

-- Create sequence for global instance numbers
CREATE SEQUENCE IF NOT EXISTS global_instance_seq START 1;

-- Function to auto-increment instance number
CREATE OR REPLACE FUNCTION next_instance_number()
RETURNS BIGINT AS $$
BEGIN
    RETURN nextval('global_instance_seq');
END;
$$ LANGUAGE plpgsql;