# Smash RL

I trained a bot to play Super Smash Bros. Ultimate as Mario. I included the exact model I used in the demo so you can play against him right away.

You can also record a few games against Mario and use those same games to train a bot to play like you!

## Play against Mario

[Here’s how I connected the bot to Ultimate 1.0.0 on Windows.](docs/setup.md) Keep that PowerShell window open so you can use the same `$root` for the commands below.

I play on Battlefield with one stock, no items and no timer. At character select, **set both players to human**, put Mario on P1 and pick whoever you want on P2. The bot takes over P1 once the game starts.

```powershell
python -m bot probe --root "$root" --port 1
python -m bot play --root "$root" --port 1 --record local/versus.jsonl
```

The first command checks the connection to P1. Start the match when you see “Waiting for game 1.”

If you just want to play, leave off `--record local/versus.jsonl`. If you’re recording a few games, give each one a new filename.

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
