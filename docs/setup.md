# Play your first game

I used Python 3.12, Eden 0.2.1 and Ultimate **1.0.0** on Windows. The recorder reads specific locations in that version of the game. If you already have Ultimate running with Skyline, here’s how to connect Mario.

## Build the recorder

Open PowerShell in the repo and run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r recorder/requirements.txt
python recorder/build.py --fetch
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

The build prints the path to `recorder/build/frame_map.nro`. That’s the plugin you’ll use for both playing and recording. If you just want to record, you can stop after the build. For the demo bot alone, install NumPy with `python -m pip install numpy` instead of installing the training dependencies and running the tests.

## Connect the game

1. Close the game. Put one copy of `frame_map.nro` in the Skyline plugins folder for Ultimate. With portable Eden, mine goes under `user/sdmc/atmosphere/contents/01006A800016E000/romfs/skyline/plugins/`.
2. To play or train live, you’ll also need a working libultimate controller bridge and its HID hook. The recorder works on its own if you’re playing both sides yourself or recording a CPU match.
3. Find the `sdmc` folder for the profile you actually use. Change the path below to match yours and run this once before you boot the game.

```powershell
$root = "D:\Eden\user\sdmc\libultimate"
New-Item -ItemType Directory -Force -Path $root | Out-Null
New-Item -ItemType File -Force -Path (Join-Path $root "continuous-journal.on") | Out-Null
```

4. Launch Ultimate. Run `python -m bot check --root "$root"` in the same window. Each launch creates a new `run-*` directory. An empty `frame-map.bin` is normal until you start recording.

If you open a new PowerShell window later, activate the environment again and set `$root` to the same path.

## Pick your fighter

I use one stock on Battlefield, no items, no timer and default controls. Enable two controller slots. Give each slot its own controls so you can pick both fighters at character select.

| What you want to do | P1 | P2 |
| --- | --- | --- |
| Play against the demo bot | Mario, human | You, human |
| Train Mario against a CPU | Mario, human | CPU |
| Record a game | You, human | A friend or CPU |

Keep Mario set to **human** when the bot controls him. Choosing CPU gives that slot to the game’s AI. If you swap sides, use `--port 2` for the bot.

If you’re just recording, run `python -m bot record --root "$root" --out local/game.jsonl` at character select and start the match.

If the bot is playing as Mario on P1, run `python -m bot probe --root "$root" --port 1`. The bridge should acknowledge a neutral input on P1. Now [pick a command](../README.md#play-against-mario), wait for the prompt and start the match. The bot lets go of the controller at the last stock. Start the next match yourself.

## If something goes wrong

| Symptom | What to check |
| --- | --- |
| The recorder can’t find the game | Check the game version, plugin folder and `$root`. Restart the game after creating `continuous-journal.on`. Look for a new run folder. |
| No response from the controller | Check the port number and HID hook. The default layout uses A to attack, B for special, X to jump, ZR to shield and L to grab. |
| The game starts but the bot waits | Run the command before the countdown. Watch the latest `frame-map.bin` for new frames. Pausing for ten seconds during a match can end the recording. |
| Capture is already active | Check for another bot or recorder first. After a crash, close the game and all writers before removing a leftover `frame-map.on` or `control_state_*.ok.json` marker. Restart if an input stays held. |
| The match ended without a result | Play to the last stock. Training stops if the recording breaks, time runs out or both players lose their last stock together. Resume from the last saved model. |

## For anyone working on the integration

The [recorder](../recorder/frame_map.cpp) runs in Skyline. The first build gets the [module header](https://github.com/ultimate-research/skyline-rs/blob/6b52d321275639f26c2371d8142550ba0013a5e4/src/mod0.s) from skyline-rs and the linker script from [cargo-skyline 3.5.0](https://crates.io/crates/cargo-skyline/3.5.0). The [build script](../recorder/build.py) checks both downloads. For an offline build, put the matching `mod0.s` and `link.T` in `recorder/build/` and omit `--fetch`.

The [Python controller](../bot/controller.py) uses the file format from DeepSmashProject/libultimate at revision `73a1e5c6b8eb18c341e6ab6725242ae4c3ed561e`. P1 maps to file index 0 and P2 to 1. The bot writes `control_state_0.json` for P1, then creates `control_state_0.ok.json`. The bridge removes the marker when it reads the input. The bot waits for that acknowledgement before sending the next one.
