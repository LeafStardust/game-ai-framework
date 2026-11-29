# ROADMAP - SINGLE SOURCE OF TRUTH

Authoritative development state for Balatro Red Deck / White Stake competence
in `LeafStardust/game-ai-framework`, branch
`feat/balatro-mechanics-coverage`. This temporary branch starts from
`58eba323` on `feat/v1.0-red-white-competence`. Delete it after mechanics
coverage is complete and its verified changes are integrated back.

Last synchronized implementation HEAD:
`c57ce823`.

## Objective

Build exact, verified coverage of Balatro's mechanics, starting with everything
reachable in Red Deck / White Stake and then expanding to other decks and stakes.
For each mechanic, verify when it is legal, how it changes the game, and what
the agent can observe and act on. Include interactions that change legality or
outcomes. Prioritize verified coverage during this phase.

Keep the [Strategy Catalogue](docs/balatro/BALATRO_STRATEGY_CATALOGUE.md) and
[Strategy Contributions](docs/balatro/BALATRO_STRATEGY_CONTRIBUTIONS.md) as
the strategy references. Once the mechanics are available to the agent, use
run evidence to fine-tune niche decisions. Compare average actual Antes
cleared and report results by strategy. Training remains paused.

## Required development workflow

For every continuation:

1. Fetch `origin/feat/balatro-mechanics-coverage` and read this file from that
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

Use the [headless mechanics inventory](docs/balatro/HEADLESS_MECHANICS_COVERAGE.md)
to track supported boundaries and open item-level audits.

Start the first implementation batch at the canonical Tag skip owner. Compare
the pinned vanilla skip sequence and immediate payout Tags with the existing
Small Blind Economy path. Implement related exact payouts when all required
run counters are owned, with deterministic tests for action admission,
private progression, payout, and Double copies. Keep other Tags and Big
skip fail-closed until their respective owners are verified.

The mechanics branch bootstrap CI run `46271497600` logged 4,020 passed
and 1,621 deselected.

Speed Tag Small Blind payout is implemented in `aae70135` with action-mask
coverage in `7b17a4a8`. CI run `46283096487` logged 4 failed, 4,019 passed,
and 1,621 deselected. The newly legal action changed two seeded lifecycle
fixtures. Verify the rerun with those fixtures kept on their original paths
before marking Speed verified. Handy and Garbage remain pending the exact
run-wide hands-played and successful-round unused-discard counters.

## Held work

- Money Tree live parity remains on hold.
- Training remains paused. If training is explicitly resumed for a short
  comparison, use eight batches per setup.
- The old Ante 8 promotion and PPO study records are available in Git history.
  The repository's evidence fixtures are retained.
