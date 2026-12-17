import copy
import unittest

from trialscope.core import (build_params, parse_study, render_markdown,
                             split_by_start, summarize)

STUDY = {"protocolSection": {
    "identificationModule": {"nctId": "NCT00000001", "briefTitle": "A | test trial"},
    "statusModule": {"overallStatus": "RECRUITING", "startDateStruct": {"date": "2025-06"}},
    "sponsorCollaboratorsModule": {"leadSponsor": {"name": "Acme Bio", "class": "INDUSTRY"}},
    "designModule": {"phases": ["PHASE1", "PHASE2"], "enrollmentInfo": {"count": 40}},
    "conditionsModule": {"conditions": ["ALS"]},
    "armsInterventionsModule": {"interventions": [{"name": "AB-101"}]},
}}


def make_study(nct_id, start):
    s = copy.deepcopy(STUDY)
    s["protocolSection"]["identificationModule"]["nctId"] = nct_id
    s["protocolSection"]["statusModule"]["startDateStruct"]["date"] = start
    return s


class TestCore(unittest.TestCase):
    def test_parse_full(self):
        t = parse_study(STUDY)
        self.assertEqual(t.nct_id, "NCT00000001")
        self.assertEqual(t.phases, ["PHASE1", "PHASE2"])
        self.assertEqual(t.enrollment, 40)
        self.assertEqual(t.interventions, ["AB-101"])

    def test_parse_empty_is_safe(self):
        t = parse_study({})
        self.assertEqual(t.status, "UNKNOWN")
        self.assertEqual(t.phases, ["NA"])
        self.assertIsNone(t.enrollment)

    def test_summarize(self):
        trials = [parse_study(STUDY), parse_study({})]
        s = summarize(trials)
        self.assertEqual(s["total"], 2)
        self.assertEqual(s["industry_share"], 0.5)
        self.assertEqual(s["total_enrollment"], 40)
        self.assertEqual(s["by_phase"][0], ("PHASE1", 1))

    def test_summarize_empty(self):
        s = summarize([])
        self.assertEqual(s["total"], 0)
        self.assertIsNone(s["median_enrollment"])

    def test_build_params(self):
        p = build_params(condition="ALS", statuses=["recruiting", "completed"])
        self.assertEqual(p["query.cond"], "ALS")
        self.assertEqual(p["filter.overallStatus"], "RECRUITING,COMPLETED")
        self.assertNotIn("pageToken", p)

    def test_markdown_escapes_pipes(self):
        trials = [parse_study(STUDY)]
        md = render_markdown("ALS", summarize(trials), trials, today="2026-12-17")
        self.assertIn("A \\| test trial", md)
        self.assertIn("https://clinicaltrials.gov/study/NCT00000001", md)

    def test_split_by_start(self):
        trials = [parse_study(make_study("NCT_PAST", "2025-06")),
                  parse_study(make_study("NCT_FUTURE", "2027-03-01")),
                  parse_study(make_study("NCT_NODATE", ""))]
        started, upcoming = split_by_start(trials, "2026-12-17")
        self.assertEqual([t.nct_id for t in started], ["NCT_PAST"])
        self.assertEqual([t.nct_id for t in upcoming], ["NCT_FUTURE"])

    def test_markdown_sections_separate(self):
        trials = [parse_study(make_study("NCT_PAST", "2025-06")),
                  parse_study(make_study("NCT_FUTURE", "2027-03-01"))]
        md = render_markdown("ALS", summarize(trials), trials, today="2026-12-17")
        started_part, upcoming_part = md.split("## Upcoming")
        self.assertIn("NCT_PAST", started_part)
        self.assertNotIn("NCT_FUTURE", started_part)
        self.assertIn("NCT_FUTURE", upcoming_part)

class TestGuards(unittest.TestCase):
    def test_enrollment_outlier_excluded(self):
        big = parse_study(make_study("NCT00000002", "2025-01"))
        big.enrollment = 150_000_000
        ok = parse_study(STUDY)
        s = summarize([ok, big])
        self.assertEqual(s["total_enrollment"], 40)
        self.assertEqual(s["enrollment_outliers"], 1)
        self.assertIn("excludes 1 entries", render_markdown("x", s, [ok, big]))

    def test_cap_note(self):
        s = summarize([parse_study(STUDY)])
        s["capped"] = True
        self.assertIn("cap", render_markdown("x", s, [parse_study(STUDY)]))
if __name__ == "__main__":
    unittest.main()
