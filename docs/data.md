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
