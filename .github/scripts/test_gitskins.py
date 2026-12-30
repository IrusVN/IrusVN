import tempfile
from datetime import datetime, timezone
import unittest
from xml.etree import ElementTree as ET
from pathlib import Path
from unittest.mock import Mock

from update_gitskins import OUTPUT, add_border, join_hero, recolor, refresh, status_panel


def sample(content=""):
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        '<style>@keyframes pulse{50%{fill:#ff2f22;opacity:.7}}</style>'
        '<rect fill="#0d0506"/>' + content + '</svg>'
    )


class ProfileTests(unittest.TestCase):
    def test_stack_and_animation(self):
        icon = '<rect fill="#ff2f22"/><text fill="#ffffff">AB</text>'
        svg = sample('<g><rect fill="#180a0b"/>' + icon + '<text>Brand</text></g>')
        expected = svg.replace("#180a0b", "#0e1a2b").replace("#0d0506", "#060c16")
        expected = expected.replace("fill:#ff2f22", "fill:#3896ff")
        self.assertEqual(recolor(svg, "stack", "dark"), expected)

    def test_repo_and_link_icons(self):
        icon = '<path fill="#ff4a3f" d="M0 0"/>'
        for section in ("link", "repo"):
            result = recolor(sample(icon + '<text fill="#ff4a3f">Title</text>'), section, "dark")
            self.assertIn(icon, result)
            self.assertIn('fill="#56a9ff"', result)

    def test_bad_responses(self):
        for source in ("<html/>", sample("<script/>"), sample('<rect fill="#aa0000"/>'),
                       sample().replace("@keyframes", ""), sample().replace("#0d0506", "#fdf3ef")):
            with self.subTest(source=source), self.assertRaises(ValueError):
                recolor(source, "hero", "dark")

    def test_status_clock_and_activity_window(self):
        now = datetime(2026, 12, 30, 18, 17, tzinfo=timezone.utc)
        for mode in ("light", "dark"):
            for age, state in [(0, "ACTIVE"), (86399, "ACTIVE"), (86400, "QUIET"), (None, "QUIET")]:
                latest = None if age is None else now.timestamp() - age
                stack = (OUTPUT / f"stack-{mode}.svg").read_text()
                panel = status_panel(mode, now, latest, stack)
                style = ET.fromstring(stack).findtext("{*}style").split("@keyframes")[0].strip()
                self.assertIn("@font-face", style)
                self.assertIn(style, panel)
                self.assertIn("31 Dec 01:17", panel)
                self.assertIn(f">{state}</text>", panel)
                ET.fromstring(add_border(panel, mode))

    def test_shared_hero_border(self):
        hero = sample().replace("100 100", "860 290").replace("<rect ", '<rect height="289" ')
        root = ET.fromstring(add_border(join_hero(hero), "dark"))
        self.assertEqual(root.get("viewBox"), "0 0 860 342.68")
        self.assertEqual(root.find("{*}svg").get("y"), "290")
        self.assertEqual(len(root.findall(".//*[@id='profile-border']")), 1)
        self.assertIsNotNone(root.find(".//*[@id='track']"))

    def test_partial_download_leaves_old_images_untouched(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "hero-dark.svg"
            path.write_text("previous")
            download = Mock(side_effect=[sample().replace("100 100", "860 290"), TimeoutError()])
            with self.assertRaises(TimeoutError):
                refresh(path.parent, download)
            self.assertEqual(path.read_text(), "previous")


if __name__ == "__main__":
    unittest.main()
