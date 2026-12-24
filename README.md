# Smash RL

Play local singles against a Mario bot, train it against a CPU, or record your own matches for imitation learning. The default opponent is the demo’s Counterplay Mario (pass21). Its trained inference weights are included. You choose the match in the game. The bot takes over its assigned controller during play and releases it at the last stock.

**Private review build.** Targets Ultimate 1.0.0, itemless Battlefield stock singles, two entries, and a local Skyline environment. Start with one stock, no timer and default controls. The recorder uses version-specific offsets. Other game versions are unsupported. The Windows smoke test used Eden 0.2.1 with a CPU opponent. Physical controller play still needs verification.

## Get connected

Follow [the setup guide](docs/setup.md) to build the recorder and check your ports. You need a working local game setup, Python 3.12, the recorder, and a compatible libultimate controller bridge for play and live training. Recording alone needs no controller bridge or PyTorch. Default play needs NumPy. Training and custom checkpoints also need PyTorch. Supply your own runtime and select fighters already available in your game.

These PowerShell examples assume an activated Python environment, the repository root as the working directory and `$root` pointing at the active profile's `sdmc/libultimate` directory. Start each live command **before** starting its match. Wait for the prompt. Use fresh output filenames.

## Play against Mario

For the demo setup, play on P2 and put Mario on P1 as a **human-controlled** fighter, with a second connected controller slot. Check that the port order matches the in-game player order. Then run

```powershell
python -m bot probe --root "$root" --port 1
python -m bot play --root "$root" --port 1 --record local/versus.jsonl
```

Omit `--record` to skip the JSONL export. Counterplay plays one stock with rhythm enabled and no added observation delay. It picks a fresh seed each run. Pass `--seed 7` for a repeatable policy seed. This does not seed the game. Use `--port 2` if Mario is on the second port.

Use `--heuristic` for the simple starter or `--model local/policy.pt` for your own checkpoint. Training and imitation produce separate models and leave Counterplay unchanged.

[Counterplay](bot/counterplay) reads native fighter-end packets for both fighters and controller feedback only for Mario. Its motion features group packet IDs by the decision rules that use them. The fitted reach and tactics parameters are aggregate estimates. The 14 NumPy archives contain only numeric inference arrays loaded with pickle disabled. Compact JSONL exports omit some native features and cannot reproduce full Counterplay inference.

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
