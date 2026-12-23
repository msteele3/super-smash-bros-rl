# Smash RL

Play local singles against a Mario bot, train it against a CPU, or record your own matches for imitation learning. The starter runs without a checkpoint. You choose the match in the game. The bot takes over its assigned controller during play and releases it at the last stock.

**Private review build.** Targets Ultimate 1.0.0, itemless Battlefield stock singles, two entries, and a local Skyline environment. Start with one stock, no timer and default controls. The recorder uses version-specific offsets. Other game versions are unsupported. The native build and simulated end-to-end tests have passed. A live match with this distribution is still to be verified.

## Get connected

Follow [the setup guide](docs/setup.md) to build the recorder and check your ports. You need a working local game setup, Python 3.12, the recorder, and a compatible libultimate controller bridge for play and live training. Recording alone needs no controller bridge or PyTorch. This tree contains source and synthetic tests. Supply your own runtime and select fighters already available in your game.

These PowerShell examples assume an activated Python environment, the repository root as the working directory and `$root` pointing at the active profile's `sdmc/libultimate` directory. Start each live command **before** starting its match. Wait for the prompt. Use fresh output filenames.

## Play against Mario

Use your physical controller as P1. Put Mario on P2 as a **human-controlled** fighter, with a second connected controller slot. Check that the port order matches the in-game player order. Then run

```powershell
python -m bot probe --root "$root" --port 2
python -m bot play --root "$root" --port 2 --record local/versus.jsonl
```

Omit `--record` to skip the JSONL export. The starter uses position, speed, damage and airborne state to choose moves. It has no private model dependency. To play against a model you trained, add `--model local/policy.pt`.

## Record a demonstration and learn from it

Play a human-vs-CPU or human-vs-human game. Both sides are captured. This command leaves both controllers alone.

```powershell
python -m bot record --root "$root" --out local/demo.jsonl
python -m bot imitate local/demo.jsonl --port 1 --epochs 8 --out local/base.pt
python -m bot play --root "$root" --port 2 --model local/base.pt
```

Here P1 demonstrated the behavior and P2 will reproduce it. For several games pass multiple JSONL filenames after `imitate`, with the demonstrator on the same port in every file. A single game tests the pipeline. Learning a competent policy takes more varied data. For an existing uninterrupted v121 fighter-end journal, use `python -m bot export path/to/frame-map.bin --out local/demo2.jsonl` to extract its first complete match.

## Train and resume

Set P1 to a human-controlled Mario for the bot and P2 to an in-game CPU. Start each round yourself and wait for the next prompt before starting another. The trainer updates after each completed match and saves the latest policy and optimizer to the requested file.

```powershell
python -m bot train --root "$root" --port 1 --games 5 --out local/policy.pt
python -m bot train --root "$root" --port 1 --games 5 --model local/policy.pt --out local/next.pt
python -m bot play --root "$root" --port 2 --model local/next.pt
```

For imitation followed by reinforcement learning, start the first training command with `--model local/base.pt`. Change the match to two human slots for the final play command. Only load trusted checkpoints produced by this version.

## How it works

- [The C++ recorder](recorder/frame_map.cpp) observes fighter updates and collision events. [The reader](bot/journal.py) checks packet boundaries and session continuity and projects a small subset of each fighter-end packet. The native journal stays local.
- [The controller](bot/controller.py) sends one port's button and stick state via files. No menu automation, profile cloning, emulator launching or save editing is required.
- [Tactical options](bot/options.py) cover approach, attacks, shielding, ledge positioning and recovery. [PPO](bot/ppo.py) selects among legal options every ten native frames or when recovery eligibility changes. Rewards are +3 for an opponent stock lost, −3 for a stock lost, and 0.005 times damage dealt minus damage taken between stock changes.
- [Imitation learning](bot/agent.py) pairs a state with the next frame's five mapped buttons and left stick. An imitation checkpoint drives the pad directly in play mode. During PPO it supplies the delegate action. Without a base, delegation gives neutral input. This standalone model format does not load earlier research checkpoints.

Run `python -m unittest discover -s tests -v` for simulated controller and training tests. Run `python -m bot --help` for the command list. See [recording format and sharing review](docs/data.md) before distributing any data or weights.
