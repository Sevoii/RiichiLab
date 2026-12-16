from src.bot import Mode, RiichiLabBot
from riichienv import Action, ActionType, Observation


class TsumogiriBot(RiichiLabBot):
    def __init__(self, token: str | None, *, mode: Mode):
        RiichiLabBot.__init__(self, token, mode=mode)

    def act(self, seat: int, obs: Observation) -> Action:
        actions = obs.legal_actions()

        for a in actions:
            if a.action_type == ActionType.Tsumo or a.action_type == ActionType.Ron:
                return a

        for a in actions:
            if a.action_type == ActionType.Riichi:
                return a

        for a in actions:
            if a.action_type == ActionType.Discard:
                return a

        return Action(ActionType.Pass)


def test():
    bot = TsumogiriBot(None, mode="validate")

    scores, ranks, log = bot.test_local()

    print(scores)
    print(ranks)


if __name__ == "__main__":
    test()
