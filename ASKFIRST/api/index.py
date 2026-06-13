import sys
import os

# Add root folder to path so python can find database.py and main.py
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import app
