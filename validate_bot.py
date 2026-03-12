from src.pystyle_bot import PystyleBot
from src.tsumogiri_bot import TsumogiriBot
from dotenv import load_dotenv
import os
import asyncio

load_dotenv()

bot = PystyleBot(os.getenv("PYSTYLE_TOKEN"), "http://localhost:8002")
# bot = TsumogiriBot(os.getenv("PYSTYLE_TOKEN"))
asyncio.run(bot.run())
