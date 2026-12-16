from src.bot import Mode, RiichiLabBot
from riichienv import Action, ActionType, Observation
import requests


def clamp(a, min_val, max_val):
    return min(max(a, min_val), max_val)


class Pystyle:
    def __init__(self, pystyle_url):
        self.pystyle_url = pystyle_url

    @staticmethod
    def convert_tile(tile: int) -> int:
        if tile == 16:
            return 34
        elif tile == 52:
            return 35
        elif tile == 88:
            return 36
        else:
            return tile >> 2

    @staticmethod
    def generate_wall(obs: Observation):
        wall = [4 for _ in range(37)]
        wall[34] = 1
        wall[35] = 1
        wall[36] = 1

        for discard in obs.discards:
            for tile in discard:
                wall[Pystyle.convert_tile(tile)] -= 1

                if Pystyle.convert_tile(tile) > 33:
                    wall[tile >> 2] -= 1

        for dora in obs.dora_indicators:
            wall[Pystyle.convert_tile(dora)] -= 1

            if Pystyle.convert_tile(dora) > 33:
                wall[tile >> 2] -= 1

        for tile in obs.hand:
            wall[Pystyle.convert_tile(tile)] -= 1

            if Pystyle.convert_tile(tile) > 33:
                wall[tile >> 2] -= 1

        for player in obs.melds:
            for meld in player:
                for tile in meld[0].tiles:
                    wall[Pystyle.convert_tile(tile)] -= 1

                    if Pystyle.convert_tile(tile) > 33:
                        wall[tile >> 2] -= 1

        return wall

    @staticmethod
    def encode_to_pystyle(obs: Observation) -> dict:
        return {
            "enable_reddora": True,
            "enable_uradora": True,
            "enable_shanten_down": True,
            "enable_tegawari": True,
            "enable_riichi": True,
            "round_wind": [27, 28, 29][obs.round_wind],
            "dora_indicators": [Pystyle.convert_tile(i) for i in obs.dora_indicators],
            "hand": [Pystyle.convert_tile(i) for i in obs.hand],
            "melds": [],
            "seat_wind": [27, 28, 29, 30][obs.oya - obs.player_id],
            "wall": Pystyle.generate_wall(obs),
            "version": "0.9.1"
        }

    def get_response(self, obs: Observation) -> list:
        try:
            resp = requests.post(self.pystyle_url, json=self.encode_to_pystyle(obs), timeout=2000)
        except Exception as e:
            print("failed to fetch pystyle", e)
            return []

        turn = sum(map(len, obs.discards)) // 4 + 1

        if resp.status_code != 200:
            return []
        else:
            return [
                {
                    "tile": stat["tile"],
                    "value": stat["exp_score"][clamp(turn, 0, len(stat["exp_score"]) - 1)] if stat[
                        "exp_score"] else None,
                    "winning": stat["win_prob"][clamp(turn, 0, len(stat["win_prob"]) - 1)] if stat[
                        "win_prob"] else None,
                }
                for stat in resp.json()["response"]["stats"]
            ]


class PystyleBot(RiichiLabBot):
    PENALTY = 1700

    def __init__(self, token: str | None, pystyle_url: str, *, mode: Mode):
        RiichiLabBot.__init__(self, token, mode=mode)
        self.pystyle = Pystyle(pystyle_url)

    def act(self, seat: int, obs: Observation) -> Action:
        actions = obs.legal_actions()

        for a in actions:
            if a.action_type == ActionType.Tsumo or a.action_type == ActionType.Ron:
                return a

        for a in actions:
            if a.action_type == ActionType.Riichi:
                return a

        pystyle_data = self.pystyle.get_response(obs)
        for i in pystyle_data:
            i["score"] = i["value"] - (1 - i["winning"]) * PystyleBot.PENALTY if i["value"] is not None and i[
                "winning"] is not None else None

        pystyle_data = [i for i in pystyle_data if i["score"] is not None]

        print(f"round: {obs.kyoku_index} player: {obs.player_id} discard: {len(obs.discards[obs.player_id])}" )

        if pystyle_data:
            best_score = max(pystyle_data, key=lambda x: x["score"])
            tile = best_score["tile"]
        else:
            # TODO - add a uke bot here
            tile = None

        for a in actions:
            if a.action_type == ActionType.Discard and Pystyle.convert_tile(a.tile) == tile:
                return a

        for a in actions:
            if a.action_type == ActionType.Discard:
                return a

        return Action(ActionType.Pass)


def test():
    bot = PystyleBot(None, "http://localhost:8002", mode="validate")

    scores, ranks, env = bot.test_local()

    print(scores)
    print(ranks)


if __name__ == "__main__":
    test()
