# Recordings and release review

All training and recording commands operate locally. There is no telemetry upload. The repository uses an allowlist for source, documentation and the bundled Counterplay inference files. Keep recordings and models in a separate local directory such as `local/`. Avoid force-adding runtime files.

## What a recording contains

Each line of a `singles-v1` JSONL file represents one fighter-end update. It contains the native frame number, stocks, death counts, and two fighters in P1 and P2 order when both are available. The last row includes the final scoreboard. Some rows have an empty players list when a body is missing.

Fighter fields include numeric kind and status, position, velocity, facing, damage, jumps, motion labels, movement and guard indicators, a mapped held-button bitmask, and the main and secondary sticks. The imitation learner uses bits 0 through 4 for attack, special, jump, guard and grab, plus the main stick. Those are observed game inputs, which may differ from physical button presses. A missing control sample has a null held mask. The trainer skips incomplete pairs.

The export omits video, audio, controller IDs, wall-clock timestamps, user paths and raw memory. The more detailed binary journal stays in the emulator profile. A crashed export may leave a partial file. The learner requires a terminal row. Start a new file for the next attempt.

## Before sharing a dataset

1. Inventory each source separately. Distinguish your own local demonstrations, CPU matches, other players, and any third-party replays or videos. Document the permissions and intended uses for each. Do not assume that the right to watch or train on a recording includes redistribution.
2. Review a small sample and the complete schema. Prefer the smallest numerical feature and action set needed. Check for player identifiers, embedded data, proprietary tables, screenshots, game assets and personal filenames. Behavior patterns may still identify players.
3. Confirm consent and any contractual or platform restrictions. Keep uncertain material private pending review. Review weights separately from data and code.
4. Validate frame continuity, label alignment, game versions, duplicate matches and train/test separation. Prepare a data card describing collection, exclusions, limitations and permitted uses. Publish only after a separate decision on rights, license, destination and audience.
