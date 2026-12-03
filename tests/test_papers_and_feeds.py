"""Venue filtering, offline deep-reading generation, feeds, CCFDDL and timezones."""

from __future__ import annotations

import unittest

from tests.helpers import ServerHarness, find_paper_without_reading

from server import feeds, papers


class VenueClassifierTests(unittest.TestCase):
    def test_allowed_venue_and_distinction_matrix(self):
        cases = [
            ("AAAI 2026 Oral", "AAAI", 2026, "oral"),
            ("ACL 2026 Oral", "ACL", 2026, "oral"),
            ("CVPR 2026 Oral", "CVPR", 2026, "oral"),
            ("ICCV 2025 Oral", "ICCV", 2025, "oral"),
            ("ICLR 2026 Oral", "ICLR", 2026, "oral"),
            ("ICML 2026 Spotlight", "ICML", 2026, "spotlight"),
            ("NeurIPS 2026 Highlight", "NeurIPS", 2026, "highlight"),
            ("NeurIPS 2026 Best Paper", "NeurIPS", 2026, "award"),
        ]
        for comment, venue, year, distinction in cases:
            with self.subTest(comment=comment):
                result = papers.classify_venue(
                    {"arxiv_id": "2501.99001", "comment": comment}, current_year=2026)
                self.assertIsNotNone(result)
                self.assertEqual((result["venue"], result["venue_year"], result["distinction"]),
                                 (venue, year, distinction))
                self.assertEqual(result["verified_by"], "arxiv_comment")

    def test_acm_mm_accepts_only_best_and_outstanding_award(self):
        for detail in ("Best Paper", "Outstanding Paper", "Best Paper Award"):
            with self.subTest(detail=detail):
                result = papers.classify_venue(
                    {"arxiv_id": "2501.99002", "comment": "ACM MM 2025 " + detail},
                    current_year=2026)
                self.assertIsNotNone(result)
                self.assertEqual(result["venue"], "ACM MM")
                self.assertEqual(result["distinction"], "award")
                self.assertIn(detail, result["distinction_detail"])
        for comment in ("ACM MM 2025 Oral", "ACM MM 2025 Spotlight",
                        "ACM MM 2025 Highlight", "ACM MM 2025 Poster"):
            with self.subTest(comment=comment):
                self.assertIsNone(papers.classify_venue(
                    {"arxiv_id": "2501.99003", "comment": comment}, current_year=2026))

    def test_rejects_workshops_findings_old_editions_and_missing_evidence(self):
        cases = {
            "CVPR 2025 Workshop Oral": "workshop",
            "ACL 2025 Findings": "workshop",
            "CVPR 2022 Oral": "too_old",
            "ICCV 2022 Oral": "too_old",
            "CVPR Oral": "no_year",
            "CVPR 2026": "distinction_missing",
            "ACM MM 2025 Oral": "distinction_missing",
            "NAACL 2025 Oral": "venue_not_allowed",
            "CVPR 2026 Award": "distinction_missing",
        }
        for comment, reason in cases.items():
            with self.subTest(comment=comment):
                value, actual = papers._classify(
                    {"arxiv_id": "2501.99004", "comment": comment}, current_year=2026)
                self.assertIsNone(value)
                self.assertEqual(actual, reason)

    def test_whitelist_identity_wins_over_comment_text(self):
        result = papers.classify_venue({"arxiv_id": "2501.03841"}, current_year=2026)
        self.assertIsNotNone(result)
        self.assertEqual((result["venue"], result["venue_year"], result["distinction"]),
                         ("CVPR", 2025, "highlight"))
        self.assertEqual(result["verified_by"], "whitelist")
        self.assertTrue(result["evidence"].startswith("https://"))


class RadarParserTests(unittest.TestCase):
    def test_card_and_embedded_json_fallbacks(self):
        page = (
            '<article class="card" id="arxiv-2501.00001">'
            "<h3>Embodied World Models for Robots</h3>"
            '<a href="https://arxiv.org/abs/2501.00001v2">arXiv</a>'
            "<span>CVPR 2026 Highlight</span>"
            '<details class="bib">BibTeX @inproceedings{x}</details></article>'
            '<article class="card"><a href="https://arxiv.org/pdf/2501.00002.pdf">'
            "A Very Long Paper Title For Testing</a><span>NeurIPS 2026 Oral</span></article>"
        )
        rows = papers.parse_radar_html(page)
        self.assertEqual([row["arxiv_id"] for row in rows], ["2501.00001", "2501.00002"])
        self.assertEqual(rows[0]["title"], "Embodied World Models for Robots")
        self.assertEqual(rows[0]["bibtex"], "@inproceedings{x}")
        embedded = (
            '<script id="__NEXT_DATA__" type="application/json">'
            '{"props":{"papers":[{"arxiv_id":"2501.00003","title":"JSON title long enough",'
            '"label":"ICLR 2026 Spotlight"}]}}</script>'
        )
        rows = papers.parse_radar_html(embedded)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["arxiv_id"], "2501.00003")
        self.assertIn("ICLR 2026 Spotlight", rows[0]["raw_label"])


class FeedParserTests(unittest.TestCase):
    RSS = (
        '<?xml version="1.0"?><rss version="2.0"><channel>'
        "<item><title>T &amp; X</title><link>https://example.com/a</link><guid>g1</guid>"
        "<pubDate>Wed, 03 Dec 2026 08:00:00 GMT</pubDate>"
        '<description><![CDATA[<p>Hello <b>world</b><img src="https://x/y.png"></p>]]></description>'
        "<author>Alice</author></item></channel></rss>"
    )
    ATOM = (
        '<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><entry>'
        "<title>Atom T</title><link rel=\"alternate\" href=\"https://example.com/b\"/>"
        "<id>tag:b</id><updated>2026-12-03T08:00:00Z</updated>"
        "<summary>Sum &lt;b&gt;mary&lt;/b&gt;</summary><author><name>Bob</name></author>"
        "</entry></feed>"
    )

    def test_rss_and_atom_normalization(self):
        rss = feeds.parse_rss(self.RSS)
        self.assertEqual(len(rss), 1)
        item = list(rss)[0]
        self.assertEqual(item["title"], "T & X")
        self.assertEqual(item["summary"], "Hello world")
        self.assertEqual(item["image_url"], "https://x/y.png")
        self.assertEqual(item["published_at"], "2026-12-03T08:00:00Z")
        self.assertEqual(item["author"], "Alice")
        atom = feeds.parse_rss(self.ATOM, base_url="https://example.com")
        self.assertEqual(len(atom), 1)
        entry = list(atom)[0]
        self.assertEqual(entry["title"], "Atom T")
        self.assertEqual(entry["url"], "https://example.com/b")
        self.assertEqual(entry["published_at"], "2026-12-03T08:00:00Z")
        self.assertEqual(entry["author"], "Bob")

    def test_rss_lenient_control_character_repair(self):
        broken = self.RSS.replace("T &amp; X", "T &amp; \x01X")
        rows = feeds.parse_rss(broken)
        self.assertEqual(len(rows), 1)

    def test_telegram_public_preview_parser(self):
        html = (
            '<div class="tgme_widget_message" data-post="zaihua/123">'
            '<div class="tgme_widget_message_text">First line<br>Second line</div>'
            '<time datetime="2026-12-03T08:00:00+00:00"></time>'
            '<a class="tgme_widget_message_photo_wrap" '
            'style="background-image:url(\'https://x/y.jpg\')"></a></div>'
        )
        rows = feeds.parse_telegram(html)
        self.assertEqual(len(rows), 1)
        row = list(rows)[0]
        self.assertEqual(row["title"], "First line")
        self.assertEqual(row["summary"], "Second line")
        self.assertEqual(row["url"], "https://t.me/zaihua/123")
        self.assertEqual(row["image_url"], "https://x/y.jpg")
        self.assertEqual(row["published_at"], "2026-12-03T08:00:00Z")


class CcfddlTests(unittest.TestCase):
    SAMPLE = """
# CCFDDL fixture
- title: CVPR
  description: "IEEE/CVF Conference"
  sub: AI
  rank:
    ccf: A
  dblp: conf/cvpr
  confs:
    - year: 2027
      id: cvpr
      link: https://cvpr.thecvf.com/
      timeline:
        - abstract_deadline: 2026-11-07 23:59:59
          deadline: 2026-11-14 23:59:59
          comment: Round 1
      timezone: AoE
      date: June 2027
      place: Seattle
"""

    def test_mini_yaml_subset_and_inline_lists(self):
        document = feeds.parse_ccfddl_yaml(self.SAMPLE)
        self.assertEqual(len(document), 1)
        self.assertEqual(document[0]["title"], "CVPR")
        self.assertEqual(document[0]["rank"]["ccf"], "A")
        self.assertEqual(document[0]["confs"][0]["timeline"][0]["comment"], "Round 1")
        inline = feeds.parse_ccfddl_yaml(
            "- title: X\n  confs: []\n  tags: [a, 'b c', 3]\n")
        self.assertEqual(inline[0]["tags"], ["a", "b c", 3])
        quoted = feeds.parse_ccfddl_yaml("- title: 'it''s fine'\n  confs: []\n")
        self.assertEqual(quoted[0]["title"], "it's fine")

    def test_mini_yaml_rejects_unsupported_syntax(self):
        for text in ("a: {b: c}", "\ta: b", "a: 1\na: 2", "- title: x\n  confs:\n    - year: [\n"):
            with self.subTest(text=text):
                with self.assertRaises(feeds.YamlSubsetError):
                    feeds.parse_ccfddl_yaml(text)

    def test_timezone_conversion_matrix(self):
        cases = {
            "AoE": "2026-11-08T11:59:59Z",
            "UTC": "2026-11-07T23:59:59Z",
            "GMT": "2026-11-07T23:59:59Z",
            "UTC-7": "2026-11-08T06:59:59Z",
            "UTC+8": "2026-11-07T15:59:59Z",
            "China Standard Time": "2026-11-07T15:59:59Z",
            "UTC+05:30": "2026-11-07T18:29:59Z",
            "UTC-03:30": "2026-11-08T03:29:59Z",
        }
        for label, expected in cases.items():
            with self.subTest(label=label):
                self.assertEqual(feeds.deadline_utc("2026-11-07 23:59:59", label), expected)
        self.assertIsNone(feeds.deadline_utc("TBD", "UTC"))
        self.assertIsNone(feeds.deadline_utc("2026-11-07 23:59:59", "Mars/Olympus"))

    def test_deadline_rows_filter_and_convert(self):
        rows = feeds.deadline_rows("cvpr", feeds.parse_ccfddl_yaml(self.SAMPLE), min_year=2020)
        self.assertEqual(len(rows), 1)
        row = list(rows)[0]
        self.assertEqual(row["id"], "cvpr-2027-0")
        self.assertEqual(row["original_timezone"], "AoE")
        self.assertEqual(row["deadline_utc"], "2026-11-15T11:59:59Z")
        self.assertEqual(row["abstract_deadline_utc"], "2026-11-08T11:59:59Z")
        self.assertEqual(row["category"], "AI")

        low_rank = self.SAMPLE.replace("ccf: A", "ccf: B")
        self.assertEqual(len(feeds.deadline_rows("cvpr", feeds.parse_ccfddl_yaml(low_rank), min_year=2020)), 0)

        tbd = self.SAMPLE.replace("2026-11-14 23:59:59", "TBD")
        row = list(feeds.deadline_rows("cvpr", feeds.parse_ccfddl_yaml(tbd), min_year=2020))[0]
        self.assertIsNone(row["deadline_utc"])
        self.assertEqual(row["original_deadline_text"], "TBD")


class OfflineReadingTests(unittest.TestCase):
    def test_fourteen_sections_and_automatic_idea_bank_sync(self):
        with ServerHarness(offline=True) as harness:
            paper = find_paper_without_reading(harness)
            response = harness.post("/api/papers/%s/reading" % paper["id"], {"force": True})
            self.assertEqual(response.status, 202, response.text)
            job_id = response.json()["job"]["id"]
            harness.wait_until(
                lambda: harness.get("/api/jobs/" + job_id).json()["status"] in ("succeeded", "failed"),
                message="reading job")
            job = harness.get("/api/jobs/" + job_id).json()
            self.assertEqual(job["status"], "succeeded", job.get("error"))

            reading = harness.get("/api/papers/%s/reading" % paper["id"]).json()
            self.assertEqual(reading["status"], "ready")
            self.assertEqual(reading["generator"], "offline")
            self.assertFalse(reading["partial"])
            self.assertEqual(len(reading["sections"]), 14)
            self.assertEqual([section["index"] for section in reading["sections"]], list(range(14)))
            self.assertEqual([section["key"] for section in reading["sections"]],
                             [key for key, _ in papers.SECTIONS])
            self.assertTrue(all(section["markdown"].strip() for section in reading["sections"]))
            self.assertIn("离线结构化精读", reading["sections"][0]["markdown"])

            def synced():
                payload = harness.get("/api/ideas?paper_id=" + paper["id"]).json()
                return payload if payload.get("total", 0) >= 1 else None
            payload = harness.wait_until(synced, message="automatic §13 idea sync")
            self.assertGreaterEqual(payload["total"], 1)
            for idea in payload["items"]:
                self.assertEqual(idea["origin_type"], "paper_followup")
                self.assertEqual(idea["paper_id"], paper["id"])
                self.assertIn("### 设想", idea["original_excerpt"])
                self.assertGreaterEqual(idea["reading_version"], 1)

            sync = harness.post("/api/ideas/sync-from-papers", {"paper_id": paper["id"]}).json()
            self.assertEqual(sync["created"], 0)
            self.assertGreaterEqual(sync["skipped_existing"], 1)


if __name__ == "__main__":
    unittest.main()
