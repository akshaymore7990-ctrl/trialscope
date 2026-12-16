import unittest

from trialscope.core import build_params, parse_study, render_markdown, summarize

STUDY = {"protocolSection": {
    "identificationModule": {"nctId": "NCT00000001", "briefTitle": "A | test trial"},
    "statusModule": {"overallStatus": "RECRUITING", "startDateStruct": {"date": "2025-06"}},
    "sponsorCollaboratorsModule": {"leadSponsor": {"name": "Acme Bio", "class": "INDUSTRY"}},
    "designModule": {"phases": ["PHASE1", "PHASE2"], "enrollmentInfo": {"count": 40}},
    "conditionsModule": {"conditions": ["ALS"]},
    "armsInterventionsModule": {"interventions": [{"name": "AB-101"}]},
}}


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
        md = render_markdown("ALS", summarize(trials), trials)
        self.assertIn("A \\| test trial", md)
        self.assertIn("https://clinicaltrials.gov/study/NCT00000001", md)


if __name__ == "__main__":
    unittest.main()
