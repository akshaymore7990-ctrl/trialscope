# trialscope

One-command competitive landscape for any disease, drug or sponsor, built on the
public ClinicalTrials.gov API v2. Zero dependencies.

## Install
```bash
pip install git+https://github.com/akshaymore7990-ctrl/trialscope.git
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
v0.1, early. Offline unit tests pass in CI; live API behaviour not yet verified at scale.

## Limits
- Registry data is self-reported by sponsors and often stale.
- Multi-phase trials count in each phase they list.
- Not medical advice. Not a substitute for a proper competitive intelligence review.

## License
MIT
