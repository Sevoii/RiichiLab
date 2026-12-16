from riichienv import Action, ActionType, Observation, RiichiEnv
import websockets
import json
from tqdm import tqdm


class RiichiLabBot:
    def __init__(self, token, url="wss://game.riichi.dev/ws/validate"):
        self.headers = {"Authorization": f"Bearer {token}"}
        self.url = url

    def act(self, seat: int, obs: Observation) -> Action:
        raise NotImplementedError

    @staticmethod
    def status(obs: Observation) -> str:
        """One-line game state for the progress bar, e.g. ``E2-1 | 31,200 (2nd)``."""
        wind = "ESWN"[obs.round_wind % 4]
        me = obs.scores[obs.player_id]
        place = 1 + sum(s > me for s in obs.scores)
        return f"{wind}{obs.kyoku_index + 1}-{obs.honba} | {me:,} ({place}{['st', 'nd', 'rd', 'th'][place - 1]})"

    async def run(self, label="Game"):
        fmt = "{desc} | {n_fmt} actions | {elapsed}"
        with tqdm(desc=f"{label}: queueing", bar_format=fmt, dynamic_ncols=True) as pbar:
            async with websockets.connect(self.url, additional_headers=self.headers) as ws:
                seat, last = None, ""
                while True:
                    msg = json.loads(await ws.recv())
                    if "type" not in msg:
                        tqdm.write(str(msg))
                        continue

                    match msg["type"]:
                        case "start_game":
                            seat = msg.get("id", 0)
                            pbar.set_description_str(f"{label}: seat {seat}")
                        case "request_action":
                            obs = Observation.deserialize_from_base64(
                                msg["observation"]
                            )
                            last = self.status(obs)
                            pbar.set_description_str(f"{label}: seat {seat} | {last}", refresh=False)
                            pbar.update(1)

                            action = self.act(seat, obs)

                            try:
                                await ws.send(action.to_mjai())
                            except Exception as e:
                                tqdm.write(f"send failed: {e}")
                        case "end_game":
                            pbar.set_description_str(f"{label}: done, seat {seat} | {last}")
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
