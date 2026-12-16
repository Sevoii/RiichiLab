from src.pystyle_bot import PystyleBot
from src.tsumogiri_bot import TsumogiriBot
from src.mortal_bot import MortalBot
from src.model_s_bot import ModelSBot
from dotenv import load_dotenv
import os
import asyncio

load_dotenv()

# bot = PystyleBot(os.getenv("PYSTYLE_TOKEN"), "http://localhost:8002")
# bot = TsumogiriBot(os.getenv("PYSTYLE_TOKEN"))
# bot = MortalBot(os.getenv("MORTAL_TOKEN"), bot_type="policy", url="wss://game.riichi.dev/ws/ranked")
bot = ModelSBot(os.getenv("MODEL_S_TOKEN"))

games = 0
running = True

while running:
    try:
        asyncio.run(bot.run(label=f"Game {games + 1}"))
        games += 1
    except KeyboardInterrupt:
        running = False
