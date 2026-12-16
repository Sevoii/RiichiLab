"""Model S: the RoboIchi round-format transformer (fine-tuned Tenhou-i -> top-5 riichi.dev bots) as a RiichiLab bot.

Needs the RoboIchi repo for the model code (``ROBOICHI_PATH``, default ``../RoboIchi`` next to this repo) and its
``riichienv_ext`` extension installed in this venv (built from ``RoboIchi/riichienv_ext`` with maturin).

Per seat, the mjai events of ``obs.new_events()`` go into a ``riichienv_ext.Tokenizer(seat, format="round")``. The
decision is read at the last token of the stream (the same position ``LiveTokenizer`` uses in the arena), the round
slice goes through ``ModelAgent._decide`` (greedy factored heads), and the chosen Mortal-46 action is pushed back into
the stream. Calls can lose to another seat's call / ron, so response answers are held until the next events show
whether they happened (the arena drops preempted calls the same way).
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
from riichienv import Action, ActionType, Observation

ROOT = Path(__file__).resolve().parents[1]
ROBOICHI_PATH = Path(os.getenv("ROBOICHI_PATH", ROOT.parent / "RoboIchi"))
if str(ROBOICHI_PATH) not in sys.path:
    sys.path.append(str(ROBOICHI_PATH))

import riichienv_ext as X  # noqa: E402
import torch  # noqa: E402
from roboichi.arena.model_agent import ModelAgent  # noqa: E402
from roboichi.model import actions as A  # noqa: E402

from src.bot import Mode, RiichiLabBot  # noqa: E402

DEFAULT_CHECKPOINT = ROOT / "src" / "model_s" / "round-tenhoui-top5-finetune"

KAN, RON, PASS = 42, 43, 45
CALLS = {"chi", "pon", "daiminkan"}


class _Seat:
    """Token stream of one seat plus a log of everything pushed into it (to replay for a tentative kan)."""

    def __init__(self, seat):
        self.seat = seat
        self.log = []    # ("ev", json) | ("act", (action, mask, kan_select))
        self.held = []   # response answers not yet pushed: [(action, mask, kan_select)]
        self.tk = self._fresh()

    def _fresh(self):
        return X.Tokenizer(seat=self.seat, format="round")

    def push_event(self, ev):
        self.tk.push_mjai(ev)
        self.log.append(("ev", ev))

    def push_action(self, action, mask, kan_select=False):
        self.tk.push_action(self.seat, int(action), int(mask), kan_select)
        self.log.append(("act", (int(action), int(mask), kan_select)))

    def tentative(self, held):
        """A copy of the stream with `held` actions pushed (the stream itself is unchanged)."""
        t = self._fresh()
        for kind, x in self.log:
            if kind == "ev":
                t.push_mjai(x)
            else:
                t.push_action(self.seat, x[0], x[1], x[2])
        for a, m, ks in held:
            t.push_action(self.seat, a, m, ks)
        return t

    def resolve_held(self, events):
        """Push or drop the held response answers, given the events that followed them."""
        if not self.held:
            return
        action = self.held[0][0]
        keep = True
        if 38 <= action <= KAN or action == RON:
            first = next((e for e in events if e["type"] in CALLS | {"hora", "ryukyoku"}), None)
            if action == RON:
                keep = first is not None and first["type"] == "hora" and first.get("actor") == self.seat
            else:
                keep = first is not None and first["type"] in CALLS and first.get("actor") == self.seat
        if keep:
            for a, m, ks in self.held:
                self.push_action(a, m, ks)
        self.held = []


class ModelSBot(RiichiLabBot):
    def __init__(self, token: str | None, *, mode: Mode, checkpoint=DEFAULT_CHECKPOINT, device=None):
        RiichiLabBot.__init__(self, token, mode=mode)
        device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.agent = ModelAgent(str(checkpoint), device=device, greedy=True, kv_cache=False,
                                amp="bf16" if device.startswith("cuda") else None)
        if not self.agent.round:
            raise ValueError(f"{checkpoint} is not a round-format checkpoint")
        self.seats = {}

    # -- model ---------------------------------------------------------------------------------------------------
    def _decide(self, tk, mask, kan_select=False):
        """Mortal-46 action (or de-red kan tile type) for the decision at the end of `tk`'s stream."""
        if mask & (mask - 1) == 0:  # forced
            return mask.bit_length() - 1
        tok = tk.tokens()
        s = ModelAgent._round_sample(tok, len(tok["kind"]) - 1)
        m = np.array([mask], np.uint64)
        ks = np.array([kan_select])
        leg = A.head_legal(m.astype(np.int64), ks)
        s["dec_mask"] = m
        s["dec_kan_select"] = ks
        s["dec_turn_m"] = leg["turn"].astype(np.int8)
        s["dec_disc_m"] = leg["disc"].astype(np.int64)
        s["dec_resp_m"] = leg["resp"].astype(np.int8)
        return int(self.agent._decide([s])[0])

    # -- RiichiLab protocol --------------------------------------------------------------------------------------
    def act(self, seat: int, obs: Observation) -> Action:
        self.observe(seat, obs.new_events())
        return self.choose(seat, obs)

    def observe(self, seat, new_events):
        """Feed one seat's new mjai events (JSON strings) into its stream."""
        events = [json.loads(e) for e in new_events]
        if not events:
            return
        if seat not in self.seats or any(e["type"] == "start_game" for e in events):
            self.seats[seat] = _Seat(seat)
        st = self.seats[seat]
        st.resolve_held(events)
        for e in events:
            st.push_event(e)

    def choose(self, seat, obs):
        st = self.seats[seat]
        actions = obs.legal_actions()
        mask = X.legal_mask(actions)
        if mask == 0:
            return actions[0] if actions else Action(ActionType.Pass)
        response = bool(mask >> PASS & 1)

        a = self._decide(st.tk, mask)
        pushed = [(a, mask, False)]
        kan_tile = None
        if a == KAN:
            kmask = X.kan_select_mask(actions)
            t = st.tentative(pushed) if response else st.tk
            if not response:
                st.push_action(a, mask)
            kan_tile = self._decide(t, kmask, kan_select=True)
            pushed.append((kan_tile, kmask, True))
            if not response:
                st.push_action(kan_tile, kmask, True)
        elif not response:
            st.push_action(a, mask)
        if response:
            st.held = pushed

        chosen = X.resolve_action(actions, a, kan_tile=kan_tile)
        if chosen is None:
            raise RuntimeError(f"model action {a} (kan tile {kan_tile}) matches no legal action")
        return chosen


def _player_view(e, seat):
    """Mask an omniscient mjai event the way the server does for `seat` (others' draws and starting hands)."""
    e = dict(e)
    if e["type"] == "tsumo" and e["actor"] != seat:
        e["pai"] = "?"
    elif e["type"] == "start_kyoku":
        e["tehais"] = [h if s == seat else ["?"] * len(h) for s, h in enumerate(e["tehais"])]
    return json.dumps(e)


def test_local(bot, game_mode=2, seed=42):
    """Local self-play game. RiichiEnv's local ``new_events()`` drops the acting seat's events, so each seat's stream
    is built from the omniscient ``env.mjai_log`` instead (``RiichiLabBot.test_local`` does not work for this bot)."""
    from riichienv import RiichiEnv
    env = RiichiEnv(game_mode=game_mode, seed=seed)
    seen = [0] * 4
    while not env.done():
        observations = env.get_observations()
        log = env.mjai_log
        for pid in range(4):
            bot.observe(pid, [_player_view(e, pid) for e in log[seen[pid]:]])
            seen[pid] = len(log)
        for pid in range(4):
            obs = observations.get(pid)
            if obs is not None and obs.legal_actions():
                env.step({pid: bot.choose(pid, obs)})
                break
    return env.scores(), env.ranks(), env


def test():
    bot = ModelSBot(None, mode="validate")
    scores, ranks, env = test_local(bot)
    print(scores)
    print(ranks)


if __name__ == "__main__":
    test()
