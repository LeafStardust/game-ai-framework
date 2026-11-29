# ROADMAP - SINGLE SOURCE OF TRUTH

Authoritative development state for Balatro Red Deck / White Stake competence
in `LeafStardust/game-ai-framework`, branch
`feat/v1.0-red-white-competence`.

Last synchronized implementation HEAD:
`c57ce823`.

## Objective

Develop the Red Deck / White Stake agent around the
[Strategy Catalogue](docs/balatro/BALATRO_STRATEGY_CATALOGUE.md) and
[Strategy Contributions](docs/balatro/BALATRO_STRATEGY_CONTRIBUTIONS.md).
Use the deterministic headless environment to measure how far each build
gets. The primary metric is mean actual Antes cleared. Record the distribution
of Antes cleared and the strategy developed on each run, including runs
that never form a clear strategy. Ante 8 is a recorded outcome.

Compare changes with saved v8 on matched seed batches and confirm gains on
fresh seeds. Use repeated gains to decide which strategies to refine and
reassess when changes stop improving results. A strategy ranking is optional
and requires enough runs per strategy to interpret it. Keep training paused.
Higher stakes and other decks are deferred.

## Required development workflow

For every continuation:

1. Fetch `origin/feat/v1.0-red-white-competence` and read this file from that
   remote branch before acting.
2. Treat the latest remote HEAD as authoritative; synchronize the local branch
   without discarding unrelated local changes.
3. Work only the exact active task below and inspect its canonical owners and
   tests first.
4. Fix the earliest incorrect owner. Do not add rescue layers, duplicated
   mechanics, or learner-only approximations.
5. Keep unsupported or ambiguous mechanics absent from the action mask and
   fail closed.
6. Add focused deterministic regressions for each exact behavior.
7. Push coherent commits directly to this branch.
8. Use GitHub Actions as the test gate and report the exact passed/deselected
   counts from the actual job log.
9. Update and verify this roadmap after every meaningful green checkpoint.
   For Joker acquisition work, update the [headless Joker checklist](docs/balatro/HEADLESS_JOKER_CHECKLIST.md)
   in the same checkpoint. Record the verified total, the current Joker's
   status, and the next Joker from the roadmap. Count support after CI passes.
   Continue eligible Jokers sequentially while CI runs. Review completed jobs
   between implementation steps and repair failures when they surface.
10. Request a live Balatro run only for genuinely live-only validation, and
    provide the exact commands. The held Money Tree live check remains on hold.
11. If context is insufficient, synchronize this roadmap and stop rather than
    guessing.

Pinned vanilla source:
`GladdonT/balatro-source-code@895ab3a25bc6f513fa80885eb59951bf8e76bc55`.

Authoritative CI workflow: `.github/workflows/balatro-l3.yml`.

## Non-negotiable technical contract

- Preserve exact Balatro mechanics, legality, Boss rules, economy, seeded RNG,
  and public-information boundaries.
- Permanent deck truth is `G.playing_cards`; never substitute `G.deck.cards`.
- Hidden draw order and face-down card/Joker identity-to-position mappings are
  not policy-visible.
- Python `random` is not Balatro RNG.
- Training code must consume canonical environment mechanics, not redefine
  them.
- Simulator shortcuts require behavioral equivalence plus regression/parity
  coverage.
- Model checkpoints are artifacts, not strategy source of truth.
- The only canonical attempt-count interface is `--attempt N`; do not restore
  legacy attempt flags.

## Current baseline

- Last verified implementation: c57ce823. GitHub Actions run 46258784340
  logged 4,020 passed and 1,621 deselected.
- Saved v8 control: the local checkpoint at
  `$env:TEMP/balatro-ppo-v8-pilot-459830ec/checkpoint.json`.
  Training paused at 23 batches and 50,191 collected transitions.
- On the 16-seed Psychic holdout, saved v8 averaged 1.0 actual Antes
  cleared and the symbolic promotion baseline averaged 0.625 with shared
  tactics. Saved v8 averaged 0.9375 on the fresh first-shop holdout.
- The fixed D1 root shortlist respects The Psychic's scoring condition.
  No recent shop substitution became production policy.
- Use the current headless legality owners and canonical public observation.
  See the [headless Joker checklist](docs/balatro/HEADLESS_JOKER_CHECKLIST.md)
  for verified acquisition coverage.

## Exact active task

Use the strategy books to identify and implement one supported,
build-aware shop decision in the headless path. Trace the existing Bond
development and build evaluation owners first. Reuse those owners for
strategic decisions and run attribution. Record the build's strategy
and development rank at Ante boundaries and at the end of the run.
Add deterministic regressions and compare against saved v8 on a paired
seed batch with identical tactics. Report mean Antes cleared, distribution,
and seed count and outcomes per strategy. Scope fine-tuning to strategies
with enough evidence. The seed-specific Droll versus Scary Face screen
is closed without running it.

## Held work

- Money Tree live parity remains on hold.
- Training remains paused. If training is explicitly resumed for a short
  comparison, use eight batches per setup.
- The old Ante 8 promotion and PPO study records are available in Git history.
  The repository's evidence fixtures are retained.
