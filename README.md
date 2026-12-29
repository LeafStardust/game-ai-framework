# game-ai-framework

A general framework for building autonomous AI agents for different games.

## Development

- [Roadmap](ROADMAP.md) — **single source of truth** for the active Balatro development path, exact checkpoint, blockers, CI gates, and next implementation task.
- [Changelog](CHANGELOG.md) — completed milestones and notable implementation changes.

The [Balatro workflow](.github/workflows/balatro-l3.yml) defines the current deterministic test selection.

## Balatro

The [Balatro development docs](docs/balatro/README.md) link to mechanics progress, strategy references, and runtime design.

Install Python dependencies:

```powershell
pip install -r requirements.txt
```

Run the live Balatro agent:

```powershell
py -m games.balatro.live
```

For a bounded Windows run, use `.\BalatroAgentToggle.bat --attempt N` with a positive integer.

On Windows, `BalatroAgentToggle.bat` keeps the ordinary win-first behavior. Use
`BalatroAgentCollectionToggle.bat` for the opt-in collection-first profile mode;
an explicitly undiscovered visible item then outranks Bond/composition strategy,
economy, and current-run win probability.

The agent still turns itself off at the first Ante-8 win. To continue into
Endless for later-Ante collection requirements, click **Continue** in Balatro and
then start either toggle again. The new supervisor resumes that already-won run
until the next real game-over state.
