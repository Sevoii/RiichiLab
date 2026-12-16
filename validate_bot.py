from src.pystyle_bot import PystyleBot
from src.tsumogiri_bot import TsumogiriBot
from src.mortal_bot import MortalBot
from src.model_s_bot import ModelSBot
from dotenv import load_dotenv
import os

load_dotenv()

# bot = PystyleBot(os.getenv("PYSTYLE_TOKEN"), "http://localhost:8002", mode="validate")
# bot = TsumogiriBot(os.getenv("PYSTYLE_TOKEN"), mode="validate")
# bot = MortalBot(os.getenv("MORTAL_TOKEN"), mode="ranked", bot_type="policy")
bot = ModelSBot(os.getenv("MODEL_S_TOKEN"), mode="validate")

bot.run_forever()
