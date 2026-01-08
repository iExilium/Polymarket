#!/usr/bin/env python3
"""
Polymarket Fee Bot - Quick Start Script

This script provides an easy way to run the Polymarket bot.
"""
import asyncio
import sys
import os

# Add src to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.bot import run_bot, main


if __name__ == "__main__":
    main()
