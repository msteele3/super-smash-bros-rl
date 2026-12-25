# What gets recorded?

If you played Mario as P2 and saved the match with `--record local/versus.jsonl`, that file has both sides of the game. To train on your inputs, use `--port 2`. Use `--port 1` to learn from Mario instead.

```powershell
python -m bot imitate local/versus.jsonl --port 2 --out local/me.pt
```

You’ll find two recordings on your machine.

| File | What I use it for |
| --- | --- |
| `local/versus.jsonl` | Inspecting a match and training a bot from the players’ inputs. You pick the filename. |
| `$root/run-*/frame-map.bin` | Feeding the full game state to Counterplay. One file can hold several games from the same session. |

The bot reads the binary file during play, even if you skip the JSONL export. It can get large. Once you close the game, you can move older run folders elsewhere. Keep the binary if you’ll need the full set of inputs to Counterplay later.

## Look at a frame

Run this in PowerShell to see your side of the first frame. PowerShell starts counting at zero, so `players[1]` is P2.

```powershell
$frame = Get-Content local/versus.jsonl -TotalCount 1 | ConvertFrom-Json
$frame.players[1] | Format-List
```

Each line is one game update. The format is `singles-v1`.

| Field | Meaning |
| --- | --- |
| `frame` | The recorder’s frame number for this session. |
| `stocks`, `deaths` | Two counts in P1, P2 order. The last line gives you the final score. |
| `players` | Both fighters in the same order. This list is empty when one fighter is missing, for example after a KO. |
| `position`, `speed`, `facing`, `damage` | Where the fighter is, how fast they’re moving, which way they face and their damage percent. |
| `kind`, `status`, `motion_name` | Fighter ID, game status ID and a short name for recognized moves. An empty name means the reader didn’t recognize the motion. |
| `held`, `stick`, `sub_stick` | Buttons the game registered and the positions of both sticks. A missing button sample is `null`. |

## How the bot learns from a game

The [imitation trainer](../bot/agent.py) pairs the state on one frame with the selected player’s controls on the next. It uses the left stick and the first five bits of `held` for attack, special, jump, shield and grab. For example, `held = 5` means attack and jump were both held. The second stick is available in the recording.

Use one complete game per JSONL file. The trainer skips pairs with missing players or inputs and rejects gaps in the frame numbers. If a recording gets interrupted, use a new filename for your next game.

The [Counterplay reader](../bot/counterplay/frames.py) uses more detail than the JSONL export. It reads both fighters’ movements and only Mario’s controller feedback. The other player’s button presses are available to the recorder for training.

## Sharing a game

Recordings stay on your machine. I keep mine under `local/`, which Git ignores. If you want to share one, check with the other player first and look through the exported fields. For a collection of games, keep track of who played, how you got each recording and what you have permission to share.

## Public Counterplay data

The [dataset card](https://huggingface.co/datasets/msteele3/smash-counterplay-data) documents two views of the same games. The 274 MB tensor collection contains the supervised examples used by the core movement and move-outcome predictors, plus held-out examples. The 741 MB compact collection contains 24,461,025 paired simulation ticks from 8,240 automated games. It excludes the terminal scoreboard tick. Both collections use the same remapped integer IDs. Original paths and session names stay private.

### Train or experiment offline

The [README](../README.md#retrain-counterplay-from-the-public-dataset) shows how to start. The trainer uses the same input layout, hidden layers (192, 192, 96), weighted objectives, AdamW and one-cycle schedule as the original. By default it fits seeds 391, 392 and 393 for 23 movement epochs and 32 attack epochs. Each run saves the epoch with the lowest weighted development loss. It checks the exported arrays against PyTorch using the playable NumPy runtime. Hardware and library versions can change the result.

- `--smoke` trains both tasks on one shard per split for one epoch with one seed. Use this to check installation, not to measure performance.
- `--task attack --seeds 391 --epochs 2` runs a shorter experiment. The other task names are `world` and `both`.
- `--data PATH` selects the dataset directory. Omit `--download` for local-only use. Use the same dataset revision as the trainer. The full run keeps one task in memory at a time. Try `--device cpu` if GPU memory is limited.
- `training.json` records the dataset revision, device, row counts, development history and selected epochs. Output files use the numeric NPZ layout of the bundled predictors. Use [the complete directory with --predictors](../README.md#play-with-retrained-predictors). The imitation and PPO `--model` option cannot load them as standalone policies.

The trainer uses 6,540 fit games and 790 development games. Leave the 567 test games and 293 transfer games untouched until final evaluation. Do not use the 50 reserved exhibitions as an independent benchmark because some share sessions with the other splits. Never include outcome metadata or future targets in the input. The public data does not include the human-opponent study or every auxiliary model's training examples.

### Inspect compact games

Use the Hugging Face CLI installed above. For the full compact collection, replace both filenames with `--include "states/*.npz" --include "manifest.json"` after the options.

```sh
hf download msteele3/smash-counterplay-data manifest.json states/fit-000.npz --repo-type dataset --local-dir local/states
```

```python
import numpy as np

with np.load("local/states/states/fit-000.npz", allow_pickle=False) as shard:
    games, offsets, state = shard["games"], shard["offsets"], shard["state"]
    for game, start, end in zip(games, offsets[:-1], offsets[1:], strict=True):
        game_id, session, opponent, exhibition, p1_win, receipt = game
        mario = state[start:end, 0]
        print(game_id, len(mario), mario["dmg"].max())
```

Game IDs join the two views even when shard filenames differ. The original game records remain private. The compact arrays support new offline analyses but omit information needed to replay a native session. MIT covers the original compilation and annotations as described on the dataset card.
