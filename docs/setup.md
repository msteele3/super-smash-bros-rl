# Local setup and first match

## Build the recorder

Use Python 3.12 in a clean environment. From the checkout root in Windows PowerShell, run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r recorder/requirements.txt
python recorder/build.py --fetch
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

The last two commands are for training, playing and tests. The native build cross-compiles for AArch64. It checks the packet layout, inline handlers and NRO header. The linker may warn about the missing executable entry point and a header relocation. The target is a loadable plugin. Check for a successful exit and the printed output path.

The first build downloads two hash-checked build inputs, [Skyline's module header](https://github.com/ultimate-research/skyline-rs/blob/6b52d321275639f26c2371d8142550ba0013a5e4/src/mod0.s) and the linker script from [cargo-skyline 3.5.0](https://crates.io/crates/cargo-skyline/3.5.0). For an offline build supply the matching `mod0.s` and `link.T` in `recorder/build/` and omit `--fetch`. Neither dependency is vendored here.

## Connect an existing local setup

1. Start with your own working Ultimate **1.0.0** environment with [Skyline](https://github.com/skyline-dev/skyline) and NRO hooks already supported. Use offline local play. Close the game while changing plugins. Use a dedicated profile with no other recorder or controller writer running.
2. Place your newly built `recorder/build/frame_map.nro` in the active title's Skyline plugins directory. In a portable Eden profile this is usually `user/sdmc/atmosphere/contents/01006A800016E000/romfs/skyline/plugins/`. Ensure there is only one copy. Keep the game installation and profile outside the checkout.
3. For play and training, enable a compatible [libultimate controller bridge](https://github.com/DeepSmashProject/libultimate/blob/73a1e5c6b8eb18c341e6ab6725242ae4c3ed561e/plugin/src/controller.rs) and its HID hook in that profile. Its stock game-state reader may expect symbols missing on 1.0.0. This project only uses the pad protocol. Verify it with `probe` before relying on it. Use default mapping with A for attack, B for special, X for jump, ZR for shield and L for grab.
4. In the same shell, set the bridge directory to your actual path and enable per-boot recording before starting the game.

```powershell
$root = "D:\Eden\user\sdmc\libultimate"
New-Item -ItemType Directory -Force -Path $root | Out-Null
New-Item -ItemType File -Force -Path (Join-Path $root "continuous-journal.on") | Out-Null
```

5. Boot normally. Once the game has loaded, verify the selected profile with `python -m bot check --root "$root"`. This checks the registered file structure. An old registration can persist after shutdown. A fresh boot should create a new run directory. Keep `frame-map.on` absent until the command starts. The CLI owns this marker and removes it afterwards.
6. Select two controllers in player order. For human vs bot, connect your physical controller to the human port. Assign a separate enabled slot to the bot, with an independent input mapping for menu selection. Don't set the bot slot to CPU. For training against the game CPU, only the opponent should be CPU. Verify that a human can navigate the menus on their own port.
7. At character selection, run `python -m bot probe --root "$root" --port 1` for Counterplay Mario on P1 (use `--port 2` for P2). This sends one neutral report to that port and waits for the bridge to acknowledge it. The CLI uses one-based player numbers. Bridge file indices start at zero. No other port is written.
8. Run the [play, record or train command](../README.md) and then start a regular itemless Battlefield singles game. Keep the emulator running at normal speed. Let it finish by stock loss. A timeout, simultaneous KO, discontinuity or missing final scoreboard aborts the update. A multi-game run still requires manual rematches.

## Troubleshooting

- **No registered journal** — check the profile, version, plugin load and continuous marker. Restart after enabling continuous mode. A zero-byte file before the first capture is normal.
- **No controller acknowledgement** — stop the command and check the selected slot, HID hook and controller bridge. A marker left by a failed command can represent pending input. Stop the game and all writers before clearing stale markers in your own dedicated profile. Restart if a controller stays held.
- **No frames** — run the command before the countdown. Verify a new `run-*/frame-map.bin` grows while the marker exists. A pause of more than ten seconds during a match can interrupt capture. Keep sufficient free disk space. Continuous native journals grow without a size limit and remain in the profile after exit.
- **Wrong behavior** — begin with Mario on Battlefield, default controls and a single stock. Status names and guard detection use a limited motion dictionary. Unknown motions have empty labels. The compact reader excludes assists and secondary bodies. Use simple single-body fighters for initial verification.

## Live review checklist

Verify recorder registration after a fresh boot, controller acknowledgement, movement of only the bot slot, release on match end, export of a complete human game, a successful imitation fit, and one completed PPO update followed by loading the saved model. Record version numbers and any failure messages without attaching private profiles or game files.
