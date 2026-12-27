#!/usr/bin/env python3
"""Fast, dependency-free regression checks for the MAJORFIT static app."""
from __future__ import annotations

import re
import subprocess
import tempfile
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "index.html"
SW = ROOT / "sw.js"
CSS = ROOT / "assets" / "majorfit-editorial.css"


class AppParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.ids: list[str] = []
        self.scripts: list[tuple[str, str]] = []
        self._script_type = ""
        self._script_src = ""
        self._script_data: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        element_id = values.get("id")
        if element_id:
            self.ids.append(element_id)
        if tag.lower() == "script":
            self._script_type = values.get("type", "") or ""
            self._script_src = values.get("src", "") or ""
            self._script_data = []

    def handle_data(self, data: str) -> None:
        if self._script_type is not None and not self._script_src:
            self._script_data.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "script":
            if not self._script_src and self._script_type != "application/ld+json":
                self.scripts.append((self._script_type, "".join(self._script_data)))
            self._script_type = ""
            self._script_src = ""
            self._script_data = []


def main() -> int:
    source = INDEX.read_text(encoding="utf-8")
    parser = AppParser()
    parser.feed(source)

    duplicates = sorted({value for value in parser.ids if parser.ids.count(value) > 1})
    assert not duplicates, f"duplicate HTML ids: {duplicates}"

    portal_start = source.index('id="portalView"')
    details_start = source.index('id="detailsView"')
    first_step = source[portal_start:details_start]
    second_step = source[details_start:source.index('id="resultView"')]
    for required in ("inAge", "inHeight", "inWeight", "toDetailsBtn", "portalBudgetChips"):
        assert f'id="{required}"' in first_step, f"first step missing {required}"
    for forbidden in ("portalOccChips", "portalTasteChips", "mfPhotoInput"):
        assert f'id="{forbidden}"' not in first_step, f"{forbidden} leaked into first step"
    for required in ("portalOccChips", "portalTasteChips", "mfPhotoInput", "calcBtn", "skipDetailsBtn", "detailsBackBtn"):
        assert f'id="{required}"' in second_step, f"second step missing {required}"

    for token in (
        "function showIntakeStep",
        "function renderResultNow",
        "function sizeFitEvidence",
        "function sizeFitEvidenceText",
        "function renderWardrobe",
        "function loadProducts",
    ):
        assert token in source, f"expected app behavior missing: {token}"

    assert "키·몸무게와 일반적인 사이즈 기준으로 계산한 추정값" in source
    assert "반복 경향을 판단하기에는 기록이 아직 부족합니다" in source
    assert "buy-fit-evidence" in CSS.read_text(encoding="utf-8")
    assert "round55" in source and "round55" in SW.read_text(encoding="utf-8")
    assert (ROOT / "data" / "products.json").is_file()
    assert (ROOT / "data" / "products-ably.json").is_file()
    assert (ROOT / "data" / "products-temuali.json").is_file()

    node = subprocess.run(["node", "--version"], capture_output=True, text=True)
    if node.returncode == 0:
        checked = 0
        for _, script in parser.scripts:
            if not script.strip():
                continue
            with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8") as handle:
                handle.write(script)
                handle.flush()
                result = subprocess.run(["node", "--check", handle.name], capture_output=True, text=True)
            assert result.returncode == 0, result.stderr
            checked += 1
        print(f"PASS: HTML ids, two-step onboarding, feature guards, assets and {checked} inline JS block(s)")
    else:
        print("PASS: HTML ids, two-step onboarding, feature guards and assets (Node.js unavailable; JS syntax check skipped)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
