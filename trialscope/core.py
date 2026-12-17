"""Fetch, parse and summarize ClinicalTrials.gov studies (API v2). Stdlib only."""
from __future__ import annotations

import json
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from dataclasses import asdict, dataclass, field, fields
from datetime import date

BASE_URL = "https://clinicaltrials.gov/api/v2/studies"
USER_AGENT = "trialscope/0.1 (+https://github.com/akshaymore7990-ctrl/trialscope)"
ENROLLMENT_OUTLIER = 100_000  # registry entries above this are usually typos
PHASE_ORDER = {"EARLY_PHASE1": 0, "PHASE1": 1, "PHASE2": 2, "PHASE3": 3, "PHASE4": 4, "NA": 5}


@dataclass
class Trial:
    nct_id: str
    title: str
    status: str
    phases: list[str]
    sponsor: str
    sponsor_class: str
    enrollment: int | None
    start_date: str
    conditions: list[str] = field(default_factory=list)
    interventions: list[str] = field(default_factory=list)

    @property
    def url(self) -> str:
        return f"https://clinicaltrials.gov/study/{self.nct_id}"

    def to_row(self) -> dict:
        row = asdict(self)
        for key in ("phases", "conditions", "interventions"):
            row[key] = "|".join(row[key])
        row["url"] = self.url
        return row


CSV_FIELDS = [f.name for f in fields(Trial)] + ["url"]


def parse_study(study: dict) -> Trial:
    ps = study.get("protocolSection", {})
    ident = ps.get("identificationModule", {})
    status = ps.get("statusModule", {})
    sponsor = ps.get("sponsorCollaboratorsModule", {}).get("leadSponsor", {})
    design = ps.get("designModule", {})
    arms = ps.get("armsInterventionsModule", {})
    return Trial(
        nct_id=ident.get("nctId", ""),
        title=ident.get("briefTitle", ""),
        status=status.get("overallStatus", "UNKNOWN"),
        phases=design.get("phases") or ["NA"],
        sponsor=sponsor.get("name", "Unknown"),
        sponsor_class=sponsor.get("class", "UNKNOWN"),
        enrollment=design.get("enrollmentInfo", {}).get("count"),
        start_date=status.get("startDateStruct", {}).get("date", ""),
        conditions=ps.get("conditionsModule", {}).get("conditions", []),
        interventions=[i.get("name", "") for i in arms.get("interventions", [])],
    )


def build_params(condition=None, intervention=None, sponsor=None,
                 statuses=None, page_size=100, page_token=None) -> dict:
    params = {"format": "json", "pageSize": str(page_size)}
    if condition:
        params["query.cond"] = condition
    if intervention:
        params["query.intr"] = intervention
    if sponsor:
        params["query.spons"] = sponsor
    if statuses:
        params["filter.overallStatus"] = ",".join(s.upper() for s in statuses)
    if page_token:
        params["pageToken"] = page_token
    return params


def _get_json(params: dict, retries: int = 3) -> dict:
    url = BASE_URL + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            raise
        except urllib.error.URLError:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            raise
    raise RuntimeError("unreachable")


def fetch_trials(*, condition=None, intervention=None, sponsor=None,
                 statuses=None, max_results=200) -> list[Trial]:
    if not any([condition, intervention, sponsor]):
        raise ValueError("Give at least one of condition, intervention or sponsor.")
    trials: list[Trial] = []
    token = None
    while len(trials) < max_results:
        size = min(1000, max_results - len(trials))
        data = _get_json(build_params(condition, intervention, sponsor,
                                      statuses, size, token))
        trials.extend(parse_study(s) for s in data.get("studies", []))
        token = data.get("nextPageToken") or data.get("pageToken")
        if not token or not data.get("studies"):
            break
    return trials[:max_results]


def summarize(trials: list[Trial]) -> dict:
        enroll = [t.enrollment for t in trials if t.enrollment]
    typical = [e for e in enroll if e <= ENROLLMENT_OUTLIER]
    phases = Counter(p for t in trials for p in t.phases)
    n = len(trials)
    return {
        "total": n,
        "by_status": Counter(t.status for t in trials).most_common(),
        "by_phase": sorted(phases.items(), key=lambda kv: PHASE_ORDER.get(kv[0], 99)),
        "top_sponsors": Counter(t.sponsor for t in trials).most_common(10),
        "industry_share": (sum(t.sponsor_class == "INDUSTRY" for t in trials) / n) if n else 0.0,
        "total_enrollment": sum(typical),
        "enrollment_outliers": len(enroll) - len(typical),
        "capped": False,
        "median_enrollment": statistics.median(enroll) if enroll else None,
    }


def split_by_start(trials: list[Trial], today: str, top_n: int = 15):
    """Return (recently_started, upcoming). Trials with no start date are skipped.

    Dates are ISO strings ("2025-06" or "2025-06-15"), so string comparison works.
    A month-only date in the current month counts as started.
    """
    dated = [t for t in trials if t.start_date]
    started = sorted((t for t in dated if t.start_date <= today),
                     key=lambda t: t.start_date, reverse=True)[:top_n]
    upcoming = sorted((t for t in dated if t.start_date > today),
                      key=lambda t: t.start_date)[:top_n]
    return started, upcoming


def _cell(text: str, limit: int = 80) -> str:
    text = (text or "").replace("|", "\\|").replace("\n", " ")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _trial_table(rows: list[Trial]) -> list[str]:
    if not rows:
        return ["_None._"]
    out = ["| NCT | Title | Phase | Status | Sponsor | Start |",
           "|---|---|---|---|---|---|"]
    for t in rows:
        out.append(f"| [{t.nct_id}]({t.url}) | {_cell(t.title)} | {'/'.join(t.phases)} "
                   f"| {t.status} | {_cell(t.sponsor, 40)} | {t.start_date} |")
    return out


def render_markdown(label: str, summary: dict, trials: list[Trial],
                    top_n: int = 15, today: str | None = None) -> str:
    today = today or date.today().isoformat()
    median = summary["median_enrollment"]
    lines = [
        f"# Trial landscape: {label}", "",
        f"_Source: ClinicalTrials.gov API v2, pulled {today}._", "",
        f"- Trials retrieved: **{summary['total']}**",
        f"- Industry-sponsored (lead sponsor): **{summary['industry_share']:.0%}**",
                f"- Total enrollment (planned + actual): **{summary['total_enrollment']:,}**"
        + (f" _(excludes {summary['enrollment_outliers']} entries over "
           f"{ENROLLMENT_OUTLIER:,}, likely registry typos)_"
           if summary.get("enrollment_outliers") else ""),
        f"- Median enrollment: **{median if median is not None else 'n/a'}**", "",
        "## By phase", "",
        "_Multi-phase trials (e.g. Phase 1/2) count in each phase._", "",        
        "| Phase | Trials |", "|---|---|",
    ]
    if summary.get("capped"):
        at = lines.index("## By phase")
        lines[at:at] = [f"> **Note:** the {summary['total']}-trial cap (`-n`) was reached, so "
                        "this is a sample, not the full landscape. Rerun with a higher `-n`.", ""]
    lines += [f"| {p} | {c} |" for p, c in summary["by_phase"]]
    lines += ["", "## By status", "", "| Status | Trials |", "|---|---|"]
    lines += [f"| {s} | {c} |" for s, c in summary["by_status"]]
    lines += ["", "## Top lead sponsors", "", "| Sponsor | Trials |", "|---|---|"]
    lines += [f"| {_cell(s)} | {c} |" for s, c in summary["top_sponsors"]]

    started, upcoming = split_by_start(trials, today, top_n)
    lines += ["", f"## Recently started (latest {top_n}, start date on or before {today})", ""]
    lines += _trial_table(started)
    lines += ["", f"## Upcoming (next {top_n} planned starts after {today})", ""]
    lines += _trial_table(upcoming)
    return "\n".join(lines) + "\n"
