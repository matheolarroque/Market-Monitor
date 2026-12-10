# Validation tests for economic/logistical Maritime Chokepoint Status Engine:
# isolated vessel seizure vs wider trade disruption, Red Sea rerouting, Suez blockage,
# Panama moderate restrictions, Hormuz normal traffic under tension, recency decay, and live feeds.

from datetime import datetime, timedelta, timezone
import unittest

from analytics.maritime.chokepoint_status import assess_all_chokepoints, evaluate_chokepoint
from data_sources.maritime.maritime_advisories import CHOKEPOINT_REGISTRY
from data_sources.maritime.maritime_news import fetch_maritime_intelligence_feeds


class TestMaritimeChokepointEngine(unittest.TestCase):
    def setUp(self):
        self.ref = datetime(2026, 12, 4, 15, 0, tzinfo=timezone.utc)
        self.hormuz = next(c for c in CHOKEPOINT_REGISTRY if c["name"] == "Strait of Hormuz")
        self.bab = next(c for c in CHOKEPOINT_REGISTRY if c["name"] == "Bab el-Mandeb")
        self.suez = next(c for c in CHOKEPOINT_REGISTRY if c["name"] == "Suez Canal")
        self.panama = next(c for c in CHOKEPOINT_REGISTRY if c["name"] == "Panama Canal")
        self.danish = next(c for c in CHOKEPOINT_REGISTRY if c["name"] == "Danish Straits")
        self.malacca = next(c for c in CHOKEPOINT_REGISTRY if c["name"] == "Strait of Malacca")

    def test_isolated_danish_straits_tanker_seizure_stays_green(self):
        arts = [
            {
                "title": "UK-Seized Shadow Fleet Tanker Still Laden With Russian Oil in Danish Straits",
                "summary": "Authorities detained one shadow-fleet vessel; normal Baltic transit continues.",
                "source": "gCaptain",
                "feed_origin": "gCaptain",
                "published_dt": self.ref - timedelta(hours=6),
                "link": "https://example.com/danish1",
            }
        ]
        res = evaluate_chokepoint(self.danish, articles=arts, active_sources=["gCaptain", "Splash247", "Google News"], ref_dt=self.ref)
        self.assertEqual(res["status"], "GREEN")
        self.assertEqual(res["traffic_status"], "Normal")
        self.assertEqual(res["trade_impact"], "None")
        self.assertIn(res["geopolitical_risk"], {"Moderate", "Elevated"})

    def test_red_sea_widespread_rerouting_produces_red(self):
        arts = [
            {
                "title": "UKMTO reports missile attacks on commercial shipping in Red Sea; major carriers rerouting via Cape",
                "summary": "Bab el-Mandeb transits plunge as Maersk and MSC halt Red Sea voyages.",
                "source": "Reuters",
                "feed_origin": "Google News",
                "published_dt": self.ref - timedelta(hours=4),
                "link": "https://example.com/rs1",
            },
            {
                "title": "Bab el-Mandeb tanker traffic suspended amid Houthi drone strike",
                "summary": "EUNAVFOR confirms widespread rerouting of oil tankers.",
                "source": "gCaptain",
                "feed_origin": "gCaptain",
                "published_dt": self.ref - timedelta(hours=8),
                "link": "https://example.com/rs2",
            },
        ]
        res = evaluate_chokepoint(self.bab, articles=arts, active_sources=["gCaptain", "Google News"], ref_dt=self.ref)
        self.assertEqual(res["status"], "RED")
        self.assertEqual(res["traffic_status"], "Disrupted")
        self.assertEqual(res["trade_impact"], "Major")
        self.assertEqual(res["geopolitical_risk"], "Critical")

    def test_suez_canal_blockage_produces_red(self):
        arts = [
            {
                "title": "Suez Canal blocked after ultra-large vessel grounding halts all transits",
                "summary": "Suez Canal Authority confirms canal closed in both directions.",
                "source": "gCaptain",
                "feed_origin": "gCaptain",
                "published_dt": self.ref - timedelta(hours=2),
                "link": "https://example.com/suez1",
            },
            {
                "title": "Suez Canal Authority suspends convoys due to blockage",
                "summary": "Oil tankers and commercial shipping rerouting.",
                "source": "Splash247",
                "feed_origin": "Splash247",
                "published_dt": self.ref - timedelta(hours=3),
                "link": "https://example.com/suez2",
            },
        ]
        res = evaluate_chokepoint(self.suez, articles=arts, active_sources=["gCaptain", "Splash247"], ref_dt=self.ref)
        self.assertEqual(res["status"], "RED")
        self.assertEqual(res["trade_impact"], "Major")

    def test_panama_moderate_capacity_restriction_stays_green_moderate_impact(self):
        arts = [
            {
                "title": "Panama Canal Authority announces mild draft restriction for Neopanamax locks",
                "summary": "Slot adjustment causes minor waiting times.",
                "source": "Splash247",
                "feed_origin": "Splash247",
                "published_dt": self.ref - timedelta(hours=12),
                "link": "https://example.com/pan1",
            }
        ]
        res = evaluate_chokepoint(self.panama, articles=arts, active_sources=["gCaptain", "Splash247", "Google News"], ref_dt=self.ref)
        self.assertEqual(res["status"], "GREEN")
        self.assertEqual(res["trade_impact"], "Moderate")
        self.assertIn(res["geopolitical_risk"], {"Elevated", "High"})

    def test_hormuz_normal_operations_under_elevated_tensions_stays_green(self):
        res = evaluate_chokepoint(self.hormuz, articles=[], active_sources=["gCaptain", "Splash247", "Google News"], ref_dt=self.ref)
        self.assertEqual(res["status"], "GREEN")
        self.assertEqual(res["traffic_status"], "Normal")
        self.assertEqual(res["geopolitical_risk"], "Elevated")
        self.assertEqual(res["confidence"], "High")

    def test_stale_incident_expires_after_14_days(self):
        old_arts = [
            {
                "title": "Suez Canal temporarily blocked after vessel grounding",
                "summary": "Suez Canal Authority halted convoy.",
                "source": "gCaptain",
                "feed_origin": "gCaptain",
                "published_dt": self.ref - timedelta(days=20),
                "link": "https://example.com/old",
            }
        ]
        res = evaluate_chokepoint(self.suez, articles=old_arts, active_sources=["gCaptain", "Splash247"], ref_dt=self.ref)
        self.assertEqual(res["status"], "GREEN")
        self.assertEqual(res["score"], 0.0)

    def test_all_providers_failed_low_confidence_never_grey(self):
        res = evaluate_chokepoint(
            self.malacca,
            articles=[],
            active_sources=[],
            failed_sources=["gCaptain (URLError)"],
            ref_dt=self.ref,
        )
        self.assertIn(res["status"], {"GREEN", "RED"})
        self.assertEqual(res["confidence"], "Low")
        self.assertIn("Unavailable", res["traffic_trend"])

    def test_live_maritime_feeds_and_all_chokepoints(self):
        arts, active, failed = fetch_maritime_intelligence_feeds()
        self.assertGreater(len(active), 0)
        results = assess_all_chokepoints(arts, active, failed)
        self.assertEqual(len(results), len(CHOKEPOINT_REGISTRY))
        for r in results:
            self.assertIn(r["status"], {"GREEN", "RED"})
            self.assertIn(r["confidence"], {"High", "Moderate", "Low"})


if __name__ == "__main__":
    unittest.main()
