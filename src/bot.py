from riichienv import Action, ActionType, Observation, RiichiEnv
import websockets
import json


class RiichiLabBot:
    def __init__(self, token, url="wss://game.riichi.dev/ws/validate"):
        self.headers = {"Authorization": f"Bearer {token}"}
        self.url = url

    def act(self, seat: int, obs: Observation) -> Action:
        raise NotImplementedError

    async def run(self):
        async with websockets.connect(self.url, additional_headers=self.headers) as ws:
            seat = None
            while True:
                msg = json.loads(await ws.recv())
                if "type" not in msg:
                    print(msg)
                    continue

                match msg["type"]:
                    case "start_game":
                        seat = msg.get("id", 0)
                    case "request_action":
                        obs = Observation.deserialize_from_base64(
                            msg["observation"]
                        )
                        action = self.act(seat, obs)

                        try:
                            await ws.send(action.to_mjai())
                        except Exception as e:
                            print(e)
                    case "end_game":
                        break

    def test_local(self, game_mode=2, seed=42):
        env = RiichiEnv(game_mode=game_mode, seed=seed)

        while not env.done():
            observations = env.get_observations()

            for pid in range(4):
                obs = observations[pid]
                actions = obs.legal_actions()

                if actions:
                    action = self.act(pid, obs)
                    env.step({pid: action})
                    break

        return env.scores(), env.ranks(), env
