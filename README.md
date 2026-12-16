# Riichi Lab

This is a repo that contains some proof of concept bots. These bots currently exist:
- Random Discard
- Pystyle
- Mortal
- Model S (RoboIchi round-format transformer fine-tuned on Tenhou-i and the top 5 riichi.dev bots; `src/model_s_bot.py`)

## Setup

To run the Pystyle bot, make sure to head over to my repo https://github.com/Sevoii/mahjong-cpp to host your own Pystyle Server.

To run Model S, the RoboIchi repo must sit next to this one (or set `ROBOICHI_PATH`), its `riichienv_ext` must be installed in this venv (`maturin build --release` in `RoboIchi/riichienv_ext`, then `pip install` the wheel), and the checkpoint export (`config.json` + `model.safetensors`) goes in `src/model_s/round-tenhoui-top5-finetune/`. Its token is `MODEL_S_TOKEN` in `.env`. `python -m src.model_s_bot` plays a local test game.
