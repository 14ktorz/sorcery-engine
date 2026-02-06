#!/usr/bin/env python3
"""
Simple wrapper to run game_runner from root directory
"""
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

# Import and run
from game_runner import main

if __name__ == "__main__":
    main()
