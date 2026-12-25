# Smash RL

I trained a bot to play Super Smash Bros. Ultimate as Mario. I included the exact model I used in the demo so you can play against him right away.

You can also record a few games against Mario and use those same games to train a bot to play like you!

**Before you play:** You need a legal copy of Super Smash Bros. Ultimate **1.0.0** and access to a compatible emulator. I use Eden 0.2.1 on Windows. Live play also requires Skyline, the v121 recorder and a working libultimate controller bridge. See [setup](docs/setup.md). This repo includes the recorder source and bot. You supply the game and emulator.

## Watch Mario play a level 9 CPU

Give a fresh coding agent this prompt with the public repo link.

> Clone the public repo, open Eden visibly and run Counterplay Mario against a level 9 CPU. Use only the repo instructions and my configured offline setup. Verify the level, result and controller release.

**On a Windows PC with a saved test profile**, use the following commands from a fresh checkout. The profile is a local list of paths. All launcher and menu code comes from this repo. No physical controller is required.

```powershell
Test-Path "$env:LOCALAPPDATA\SmashRL\eden.json"
```

If that returns True, close any existing Eden session yourself before starting. An agent should stop if Eden is busy. Build the recorder in the checkout and run one stock. If you use uv, substitute `uv venv --python 3.12 .venv` and `uv pip install --python .venv\Scripts\python.exe -r recorder/requirements.txt numpy` for the first two commands.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r recorder/requirements.txt numpy
.\.venv\Scripts\python.exe recorder/build.py --fetch
.\.venv\Scripts\python.exe -m bot.eden --profile --check
.\.venv\Scripts\python.exe -m bot.eden --profile
```

Look for Battlefield, two level 9 readings, Mario vs Bowser, the winner, P1 release and profile restoration. This mode closes its own Eden window. If Eden asks to confirm closing, accept the prompt for this test session. A setup check or simulated test alone does not count as a match.

**First time here?** Follow [one-time setup](docs/setup.md#automatic-level-9-match-on-windows). You can register a dedicated test profile there or use a ready portable installation directly. For direct launch, set these paths in PowerShell after installing the recorder and bridge. This mode leaves Eden open.

```powershell
$env:SMASH_EDEN = 'D:\Eden\eden.exe'
$env:SMASH_GAME = 'D:\Games\Ultimate.xci'
python -m bot.eden --check
python -m bot.eden
```

**Manual fallback.** Open Eden and launch your copy of Ultimate. Use the emulator’s mapped keyboard or controller to navigate the menus. The Python bot takes over during the match. From the [configured PowerShell window](docs/setup.md):

1. Select one stock, no timer, no items and regular Battlefield. Set P1 to human Mario and P2 to a CPU. Pick Bowser and confirm the CPU badge reads **9**.
2. At character select, run the commands below. Use a fresh recording filename for each match.

```powershell
python -m bot check --root "$root"
python -m bot probe --root "$root" --port 1
python -m bot play --root "$root" --port 1 --record local/cpu9.jsonl
```

3. When you see “Waiting for game 1,” start the match. Leave P1 alone. Watch for Mario to move and attack, then check the winner printed after the last stock. If setup is missing, report what’s missing instead of changing a personal profile.

## Which bot should I use?

**For the strongest opponent, pick [Counterplay Mario (pass21)](https://huggingface.co/msteele3/smash-counterplay).** It’s the demo bot and the default here. Run `python -m bot play` as shown below without `--model`. With no added delay, it won **36 of 39 games (92.3%)** against level 9 CPUs.

**If you want a 100 ms observation delay, pick [Tuned](https://huggingface.co/msteele3/smash-counterplay-tuned).** It posted the best result among the delayed bots, winning **31 of 41 games (75.6%)**. Use the runner in its Hugging Face repo.

These results come from [separate CPU tests](#how-they-did-against-level-9-cpus). They don’t measure performance against human players.

## Play against Mario

[Here’s how I connected the bot to Ultimate 1.0.0 on Windows.](docs/setup.md) Keep that PowerShell window open so you can use the same `$root` for the commands below.

I play on Battlefield with one stock, no items and no timer. At character select, **set both players to human**, put Mario on P1 and pick whoever you want on P2. The bot takes over P1 once the game starts.

```powershell
python -m bot probe --root "$root" --port 1
python -m bot play --root "$root" --port 1 --record local/versus.jsonl
```

The first command checks the connection to P1. Start the match when you see “Waiting for game 1.”

If you just want to play, leave off `--record local/versus.jsonl`. If you’re recording a few games, give each one a new filename.

## Try the five bots on Hugging Face

The [Hugging Face collection](https://huggingface.co/collections/msteele3/smash-rl-counterplay-6b2d8a7770350b9df5cc33e0) includes the demo bot and four experiments. I gave the experimental bots a six-frame delay (100 ms at 60 Hz) to see how well Mario could play with slightly outdated information.

| Bot | How it plays |
| --- | --- |
| [Counterplay](https://huggingface.co/msteele3/smash-counterplay) | The demo bot included here. Mario reacts to the current frame with no added delay. |
| [Residual](https://huggingface.co/msteele3/smash-counterplay-residual) | Uses residual networks trained to predict movement and choose attacks from delayed observations. |
| [Pose](https://huggingface.co/msteele3/smash-counterplay-pose) | Estimates where both fighters are now and how fast they’re moving, then feeds those estimates to the original demo bot. |
| [Tuned](https://huggingface.co/msteele3/smash-counterplay-tuned) | Builds on Pose with fine-tuned movement and attack networks. Mario also tracks his recent button presses to time his next inputs. |
| [Readiness](https://huggingface.co/msteele3/smash-counterplay-readiness) | Adds a predictor to Residual that estimates when Mario can attack or shield again. |

Each Hugging Face repo includes its own runner. Download the one you want and run `python -B -m bot verify` from its folder to test it without starting the game. The `--model` examples below use checkpoints you train here.

### How they did against level 9 CPUs

I ran one-stock games on Battlefield with random items off. Each cell shows **wins / games**. Within each row, the bots faced the same opponents with the same policy seeds. I counted a matchup only if every bot in that test finished a verified game.

| Test | Counterplay | Counterplay with 100 ms delay | Residual | Pose | Tuned | Readiness |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Delay comparison | **36/39** | 19/39 | 21/39 | — | — | — |
| Pose pilot | — | 4/10 | — | 4/10 | — | — |
| Tuned vs. Residual | — | 21/41 | 24/41 | — | **31/41** | — |
| Readiness vs. Residual | — | 29/39 | 21/39 | — | — | 21/39 |

The demo bot won **92%** of its games in the delay comparison. With the same 100 ms delay on all three bots, **Tuned won 76%** in its head-to-head test, seven more wins than Residual. Compare results within each row because the matchups and seeds varied between tests. A dash means the bot sat out that test.

In a separate check, the demo bot went **10–0** against ten different level 9 CPUs, including Bowser, Pikachu and Captain Falcon.

## Retrain Counterplay from the public dataset

I published [the training examples and compact game states](https://huggingface.co/datasets/msteele3/smash-counterplay-data) from 8,240 automated matches. You can train the six core movement and attack predictors without a game or emulator. These are the predictors used by the demo bot. They work alongside other models and hand-written rules.

### Train on an NVIDIA GPU on Windows

Start in the repo root in PowerShell. You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and an NVIDIA driver compatible with CUDA 13.0 for this example. Run `nvidia-smi` first. If your driver supports an older CUDA version, choose a compatible [PyTorch CUDA build](https://pytorch.org/get-started/locally/) before continuing. Use a fresh environment to avoid picking up a CPU-only installation.

```powershell
nvidia-smi
uv venv --python 3.12 .venv-gpu
$env:Path = (Resolve-Path .\.venv-gpu\Scripts).Path + ";" + $env:Path
uv pip install --python .\.venv-gpu\Scripts\python.exe --torch-backend cu130 "torch==2.14.1+cu130" -r requirements.txt "huggingface_hub>=1,<3"
python -c "import torch; print(torch.__version__, torch.version.cuda); assert torch.cuda.is_available(), 'CUDA unavailable'; print(torch.cuda.get_device_name(0)); assert (torch.ones(4,device='cuda') @ torch.ones(4,device='cuda')).item()==4"
```

Check that the last command prints your GPU name and succeeds. A `+cpu` build or a CUDA version of `None` means Python is using CPU-only PyTorch. Stop and check the interpreter and installation before training. If you reopen PowerShell, repeat the PATH line so both `python` and the `hf` downloader come from this environment.

Run the short check first, then train all six networks. The explicit `--device cuda` prevents silent fallback to CPU. Use new output directories on each run.

```powershell
python -m bot.train_predictors --download --device cuda --smoke --out local/gpu-smoke
python -m bot.train_predictors --download --device cuda --out local/gpu-full
Get-Content .\local\gpu-full\training.json
```

The smoke test uses one training shard and one development shard. The full run downloads all fit and development tensors (about 252 MB), verifies checksums, then trains three movement and three attack networks. Look for `"device": "cuda"`, `"smoke": false`, six completed runs and six NPZ files. If GPU memory runs out, free up GPU memory and retry in a new directory. You can also train one task at a time with `--task world` or `--task attack`.

### Train on CPU

From the repo root in a Python 3.12 environment, try a small CPU run first.

```sh
python -m pip install -r requirements.txt "huggingface_hub>=1,<3"
python -m bot.train_predictors --download --smoke --device cpu --out local/smoke
python -m bot.train_predictors --download --device cpu --out local/predictors
```

The [trainer](bot/train_predictors.py) exports individual prediction networks and leaves the bundled models unchanged. The NPZ files are components of Counterplay. They cannot be passed to the imitation and PPO `--model` option as a complete playable bot. For the compact states, split definitions and checkpoint format, see [training data](docs/data.md#public-counterplay-data).

## Play with retrained predictors

Use the output folder from a completed two-task run with three matching seeds. Keep `training.json` and the six NPZ files together. A smoke run is too small. Counterplay checks the files before starting, prints a fingerprint for the loaded weights and retains its other models and rules. Omit `--predictors` to play with the bundled version. The separate `--model` flag is for imitation and PPO.

With the [saved Windows test profile](docs/setup.md#save-a-dedicated-test-profile-for-fresh-agents), launch one stock against a level 9 CPU. Adjust the folder if you trained elsewhere.

```powershell
$models = "local/gpu-full"
python -m bot.eden --profile --predictors "$models" --opponent fox
```

For an already running game, use the usual bridge folder and start a fresh stock after the waiting message.

```powershell
python -m bot play --root "$root" --port 1 --predictors "$models"
```

### Compare against the bundled bot

Use a fresh results directory. From a fresh clone first follow [the Windows setup above](#watch-mario-play-a-level-9-cpu), including the recorder build. Close Eden before running. Use the same Python environment for both commands.

```powershell
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
python -m bot.eden --profile --predictors "$models" --compare local/paired --check
python -m bot.eden --profile --predictors "$models" --compare local/paired
```

The launcher plays 12 offline stocks on regular Battlefield. Each version plays Bowser, Fox, Kirby, Donkey Kong, Samus and Pikachu once. Those names correspond to `--opponent bowser`, `fox`, `kirby`, `donkey`, `samus` and `pikachu`. It alternates which bot plays first and uses the same Mario seed within each pair. The CPU and game timing can vary. If the two fingerprints match, the training reproduced the original predictors exactly. Treat any win difference in that case as match variation. Six pairs are a smoke test of the integration.

Keep Eden visible and leave its controls alone. The launcher records the plan, starts and outcomes in the results directory. Each result includes the final stocks in P1/P2 order, peak damage, observed attack-button frames and the predictor fingerprint. The summary counts wins in complete pairs only. Create an empty `stop` file there to stop between games. After a stop or menu failure before a stock starts, close the test session, allow restoration, remove your stop file if present and repeat the same command to continue. A start without a verified result blocks automatic replay. Keep that partial run for review.

## Train a bot on your games

The recording has both sides of the match. Since you were P2, use `--port 2` to train on your inputs. If you’re curious how it plays, put the bot on P1 and play against it.

```powershell
python -m bot imitate local/versus.jsonl --port 2 --epochs 8 --out local/base.pt
python -m bot play --root "$root" --port 1 --model local/base.pt
```

You can pass in multiple games by listing the files after `imitate`. Just make sure you played on the same port in each game.

If you want to record yourself playing a friend or a CPU, run this before you start the game. It records both players and leaves the controllers alone.

```powershell
python -m bot record --root "$root" --out local/game.jsonl
```

## Train against a CPU

Set Mario to human on P1 and pick a CPU for P2. This runs five games and saves your model after each one. Start each game when the prompt comes up.

```powershell
python -m bot train --root "$root" --port 1 --games 5 --out local/policy.pt
```

If you want to start with the bot you trained on your own games, add `--model local/base.pt` to that command. Here’s how to give it another five games.

```powershell
python -m bot train --root "$root" --port 1 --games 5 --model local/policy.pt --out local/next.pt
```

Switch P2 back to human when you’re ready to play against it.

```powershell
python -m bot play --root "$root" --port 1 --model local/next.pt
```

Your models are saved separately, so you can always go back to the demo bot (Counterplay pass21) by leaving off `--model`.

## How it works

I wrote a [Skyline plugin](recorder/frame_map.cpp) to record what’s happening in the game frame by frame. That’s how [Counterplay Mario](bot/counterplay) knows where you are, how fast you’re moving and what move you’re doing. He gets feedback on his own controller inputs, but he can’t see which buttons you’re pressing. Once he decides what to do, [this code](bot/controller.py) sends the buttons and stick positions to the game through libultimate.

For [imitation learning](bot/agent.py), I take what was happening on one frame and pair it with the buttons you held and the position of your left stick on the next frame. For [reinforcement learning](bot/ppo.py), Mario picks from [a set of moves](bot/options.py) and gets rewarded for dealing damage and taking stocks.

You can find the [recording format here](docs/data.md). If you already have a v121 recording, this pulls out the first complete game.

```powershell
python -m bot export path/to/frame-map.bin --out local/game2.jsonl
```

Run `python -m bot play --help` for the other play options, including `--heuristic` and `--seed`. To run the tests, use `python -m unittest discover -s tests -v`.

## Where I got the idea

I saw how [Slippi AI](https://github.com/vladfi1/slippi-ai) learned to play Melee from [Project Slippi](https://slippi.gg/) replays. That got me wondering if I could record a bunch of my own games in Ultimate and play against myself.

Huge thanks to both projects for the inspiration!

## Motion labels

I used the Smash Ultimate Research Group’s [param-labels](https://github.com/ultimate-research/param-labels) to match motion IDs in my recordings to names like `attack_air_b`. I’ve included their [MIT license](THIRD_PARTY_NOTICES.md#motion-labels).

## License

The [MIT License](LICENSE) covers the bot, recorder, training code and documentation. It also covers the Counterplay model weights (`.npz`) and the lookup tables I generated (`.json`) in [bot/counterplay](bot/counterplay).

If you redistribute the motion labels, keep the [Smash Ultimate Research Group’s notice](THIRD_PARTY_NOTICES.md#motion-labels) with them.
