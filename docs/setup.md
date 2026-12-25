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

## Automatic level 9 match on Windows

This is a Windows-only shortcut for a **dedicated portable profile**. Use your own legal game copy and a working emulator. Complete the recorder and controller setup above once. You can use a mapped keyboard for setup. No separate menu scripts, private model downloads or physical controller are required for the automated match.

1. With your test profile, start Ultimate offline once. Complete first-run prompts yourself. Use English menus, default controls, normal speed and windowed Eden with its menu and status bars visible. Keep the window visible and leave the controls alone during automation.
2. Make the default local Smash rules one stock with no timer or items, regular stage selection and no stage hazards. Set P1 to human and P2 to CPU. The launcher advances through the default menus with A. It relies on your saved preset for items and timer. It checks the stage, opening stock count and fighters. Use the standard roster layout with Mario and Bowser available. Close Eden when ready.
3. For direct launch, in the same PowerShell session as your agent, set `SMASH_EDEN` and `SMASH_GAME` as shown in the [README](../README.md#watch-mario-play-a-level-9-cpu). The agent must inherit those variables or know both paths. Alternatively run this from the repo root with your own paths.

```powershell
python -m bot.eden --eden 'D:\Eden\eden.exe' --game 'D:\Games\Ultimate.xci'
```

The launcher infers the bridge folder at `user\sdmc\libultimate` next to `eden.exe`. It accepts a playable XCI or NSP. Add `--check` to check paths and idle state without launching. Only a live run can verify that the plugins work. Add `--record local/match1.jsonl` to save a private match under a new name. The recorder itself also writes a local journal.

The menu reader checks brightness patterns in the Eden window in memory. It sends P1 inputs through the bridge, including the Plus press to start. CPU level is read from the on-screen badge. Tested with Eden 0.2.1 and Ultimate 1.0.0 at an 853 × 533 client size. Other layouts, display scaling, unlock progress and slow frame rates can affect recognition. Use manual selection if the menu differs.

Press Ctrl+C to interrupt. If an input fails to release, close the game before trying again. Never clear another session’s markers. If a crash leaves `smash-rl-launch.lock` in the bridge folder, remove only that file after confirming both Eden and the launcher have exited. Direct launch leaves Eden open and the game can save its usual settings.

### Save a dedicated test profile for fresh agents

Use this optional mode only with an idle portable test installation. It requires a separate, already configured test NAND (Eden’s system and user storage) outside the portable user folder, with the rules and roster above. Game progress can persist there. Never use a personal save directory for this. The launcher does not provision storage, copy keys or change unlocks.

Build the recorder first. In your portable test installation, the global speed limit must be enabled at 100% and the storage setting in `qt-config.ini` must explicitly point at the portable `user/nand` directory. The standard Skyline plugins folder must contain `liblibultimate_plugin.nro` and `libnn_hid_hook.nro`. With Eden closed, substitute your own paths and run once.

```powershell
python -m bot.eden --save-profile --eden 'D:\Eden\eden.exe' --game 'D:\Games\Ultimate.xci' --test-nand 'D:\TestStorage'
```

The command checks the configuration and creates `%LOCALAPPDATA%\SmashRL\eden.json` containing only those three absolute paths. Keep it private. Use only a file you trust since it identifies an executable. To change paths, move the old JSON aside and register again. An agent can now use the [README commands](../README.md#watch-mario-play-a-level-9-cpu) from any fresh checkout without looking through your other projects.

`--profile --check` only inspects the setup. `--profile` temporarily selects test storage, installs this checkout’s recorder, normalizes any per-game speed override and pauses known empty recorder flags. It refuses pending inputs, held controls, unknown flags and an existing Eden process. It checks P2, requests shutdown of the Eden process it launched and restores the settings, recorder, P1 file and flags. Keep the terminal open until restoration finishes. Journals remain local.

If a crash leaves `user/smash-rl-restore`, stop and close Eden. The folder mirrors the original files relative to `user`. Review and restore them before moving that backup aside. A file created during the run may have no original in the backup. Check the recorder and P1 file before restarting. Never delete a live session’s lock.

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
