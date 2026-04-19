#!/bin/bash

# Quick start script for Freefly Bot

echo "🚀 Starting Freefly Discord Bot..."

# Check if Python 3.11+ is installed
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is required but not installed"
    exit 1
fi

# Install dependencies
echo "📦 Installing dependencies..."
pip3 install -r requirements.txt

# Check if config.yml exists
if [ ! -f config.yml ]; then
    echo "⚠️  config.yml not found! Creating from template..."
    cp config.yml.example config.yml 2>/dev/null || echo "Please create config.yml with your bot token"
fi

# Check if .env exists
if [ ! -f .env ] && [ -f .env.example ]; then
    echo "⚠️  .env not found! Copying from .env.example..."
    cp .env.example .env
    echo "⚠️  Please edit .env with your actual credentials!"
fi

# Initialize database if needed
echo "🗄️  Checking database..."
# Add database initialization here

# Run the bot
echo "🤖 Starting bot..."
python3 main.py