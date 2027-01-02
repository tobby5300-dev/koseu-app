from __future__ import annotations

import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://tobby5300-dev.github.io/koseu-app/fitcode/"


class PublicDiscoveryTests(unittest.TestCase):
    def test_guide_is_a_complete_indexable_korean_page(self):
        guide = (ROOT / "guide.html").read_text(encoding="utf-8")
        self.assertIn("<html lang=\"ko\">", guide)
        self.assertIn("<title>체형 맞춤 코디 추천 사용 가이드 | MAJORFIT Style</title>", guide)
        self.assertIn(f'<link rel="canonical" href="{BASE}guide.html">', guide)
        self.assertIn('name="robots" content="index, follow"', guide)
        self.assertIn('property="og:title"', guide)
        self.assertIn('name="twitter:card" content="summary_large_image"', guide)
        self.assertIn('"@type":"WebPage"', guide)
        self.assertIn('href="./"', guide)
        for heading in ("이용 방법", "어떤 도움을 받을 수 있나요?", "정확도와 이용 전 확인할 점", "자주 묻는 질문"):
            self.assertIn(heading, guide)
        for disclosure in ("실시간 보장이 아닙니다", "외부 전송 동의", "신발 착장을 지원하지 않으며", "개인정보나 신체정보"):
            self.assertIn(disclosure, guide)
        self.assertNotIn("무조건 정확", guide)
        self.assertNotIn("100% 정확", guide)

    def test_homepage_links_to_guide_without_changing_core_flow(self):
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="guide.html"', home)
        self.assertIn('id="portalShareBtn"', home)
        repo_readme = (ROOT.parent / "README.md").read_text(encoding="utf-8")
        self.assertIn("MAJORFIT Style 바로 체험하기", repo_readme)
        self.assertIn("서비스 사용 가이드", repo_readme)
        self.assertIn("사용자 피드백", repo_readme)
        self.assertIn("navigator.share", home)
        self.assertIn("navigator.clipboard.writeText", home)
        self.assertIn("MAJORFIT Style | 나를 가장 잘 아는 AI 스타일리스트", home)
        self.assertIn("나를 가장 잘 아는<br><span>AI 스타일리스트</span>", home)
        self.assertIn('id="toDetailsBtn"', home)
        self.assertIn('data-result-sheet="personal"', home)
        self.assertIn('data-result-sheet="today"', home)
        self.assertIn('data-result-sheet="week"', home)
        self.assertIn('id="mfAiTryOnConsent"', home)

    def test_sitemap_lists_main_and_guide_once(self):
        sitemap = ET.parse(ROOT / "sitemap.xml").getroot()
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [node.text for node in sitemap.findall("sm:url/sm:loc", ns)]
        self.assertEqual(len(locs), len(set(locs)))
        self.assertIn(BASE, locs)
        self.assertIn(BASE + "guide.html", locs)
        for loc in locs:
            self.assertTrue(loc.startswith(BASE), f"unexpected sitemap URL: {loc}")
        for mod in sitemap.findall("sm:url/sm:lastmod", ns):
            self.assertRegex(mod.text or "", r"^2027-01-02$")

    def test_robots_points_to_the_same_sitemap(self):
        robots = (ROOT / "robots.txt").read_text(encoding="utf-8")
        self.assertIn("Allow: /", robots)
        self.assertIn(BASE + "sitemap.xml", robots)


if __name__ == "__main__":
    unittest.main(verbosity=2)
