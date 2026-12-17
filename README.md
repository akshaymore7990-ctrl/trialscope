# trialscope

One-command competitive landscape for any disease, drug or sponsor, built on the
public ClinicalTrials.gov API v2. Zero dependencies.

## Install
```bash
pip install https://github.com/akshaymore7990-ctrl/trialscope/archive/refs/heads/main.zip
```

## Use
```bash
trialscope -c "amyotrophic lateral sclerosis" --status RECRUITING -n 300
trialscope -i "GLP-1" --md glp1.md --csv glp1.csv
trialscope -s "Vertex" -n 500
```

The report gives the trial count, phase mix, status mix, top lead sponsors, the
industry-sponsored share, enrollment totals and the most recent trial starts, each linked to its registry page.

## Status
v0.1. Offline tests pass in CI (Python 3.12, 3.13). Live API verified on Windows.
Note: `-n` caps how many trials are analyzed; use a high value (e.g. 2000) for a full landscape.

## Limits
- Registry data is self-reported by sponsors and often stale.
- Multi-phase trials count in each phase they list.
- Not medical advice. Not a substitute for a proper competitive intelligence review.

## License
MIT
