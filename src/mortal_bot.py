from riichienv import Observation, Action
from src.mortal.model import load_model as load_model_classic
from src.mortal_policy.model import load_model as load_model_policy

import riichi

from src.bot import RiichiLabBot


class MortalBot(RiichiLabBot):
    def __init__(self, token, bot_type="classic", url="wss://game.riichi.dev/ws/validate"):
        RiichiLabBot.__init__(self, token, url)
        if bot_type == "classic":
            self.models = [
                riichi.mjai.Bot(load_model_classic(), i)
                for i in range(4)
            ]
        else:
            self.models = [
                riichi.mjai.Bot(load_model_policy(), i)
                for i in range(4)
            ]

    def act(self, seat: int, obs: Observation) -> Action:
        resp = None
        for event in obs.new_events():
            resp = self.models[seat].react(event)

        action = obs.select_action_from_mjai(resp)
        assert action is not None, "Mortal must return a legal action"
        return action
