"""Automated tests for Phase 1 Pixel-Art Workspace and Movie-Credit SVG."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from src.config import SAMPLE_COMMITS_PATH, load_profile_config
from src.credits_formatter import build_credit_sequence
from src.gif_workspace import compute_gif_fallback_plan
from src.svg_workspace import (
    build_standalone_workspace_html,
    build_workspace_svg,
    generate_workspace_svg_file,
)
from src.validators import validate_commits_payload, validate_svg_document
from src.workspace_scene import resolve_is_daytime, theme_cycle_offset_sec


class WorkspaceSvgTests(unittest.TestCase):
    """Validate Phase 1 workspace visual generation, escaping, and constraints."""

    def setUp(self) -> None:
        self.config = load_profile_config()
        self.payload = json.loads(SAMPLE_COMMITS_PATH.read_text(encoding="utf-8"))

    def test_sample_payload_is_explicitly_labelled_and_valid(self) -> None:
        self.assertTrue(self.payload.get("is_sample_data"))
        validate_commits_payload(self.payload)

    def test_rejects_female_character_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_cfg = Path(tmp) / "profile.json"
            bad_cfg.write_text(
                json.dumps(
                    {
                        "username": "Eshtiaq-a",
                        "display_name": "Eshtiaq Ahmad",
                        "workspace": {"human_character_gender": "female"},
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_profile_config(bad_cfg)

    def test_credit_sequence_includes_opening_repos_commits_and_closing(self) -> None:
        lines, seq_height, duration = build_credit_sequence(self.payload)
        texts = [line.text for line in lines if line.text]
        joined = "\n".join(texts)

        self.assertGreater(seq_height, 200)
        self.assertGreater(duration, 10.0)
        self.assertIn("A PRODUCTION BY", joined)
        self.assertIn("ESHTIAQ AHMAD", joined)
        self.assertIn("[ SAMPLE DATA PROTOTYPE ]", joined)
        self.assertIn("SAMPLE-FINANCE-CLI", joined)
        self.assertIn("THE END?", joined)
        self.assertIn("THE JOURNEY CONTINUES.", joined)

    def test_svg_generation_escaping_and_camo_safety(self) -> None:
        svg = build_workspace_svg(self.payload, self.config)
        root = validate_svg_document(svg)
        self.assertEqual(root.attrib.get("viewBox"), "0 0 988 504")
        self.assertIn('id="monitor-screen-clip"', svg)
        self.assertIn("@keyframes scrollCredits", svg)
        self.assertIn("&lt;budget&gt; thresholds &amp;", svg)
        self.assertIn("edge totals", svg)
        self.assertNotIn("gitskins.com", svg.lower())

    def test_rejects_duplicate_commit_shas(self) -> None:
        dup_payload = {
            "is_sample_data": True,
            "commits": [self.payload["commits"][0], self.payload["commits"][0]],
        }
        with self.assertRaises(ValueError):
            validate_commits_payload(dup_payload)

    def test_gif_fallback_plan_targets_camo_budget(self) -> None:
        plan = compute_gif_fallback_plan(self.payload, fps=12)
        self.assertEqual(plan.dirty_rect, (429, 132, 246, 142))
        self.assertLessEqual(plan.max_palette_colors, 64)
        self.assertGreater(plan.total_frames, 100)

    def test_write_workspace_svg_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "workspace.svg"
            written = generate_workspace_svg_file(output_path=out)
            self.assertTrue(written.exists())
            self.assertGreater(written.stat().st_size, 5_000)

    def test_monstera_deliciosa_and_vertical_only_coffee_steam(self) -> None:
        night_svg = build_workspace_svg(self.payload, self.config, theme="night")
        validate_svg_document(night_svg)
        # Monstera fenestrations, light back leaf & rounded cream pot present
        self.assertIn("#56c95e", night_svg)
        self.assertIn("#73dc78", night_svg)
        self.assertIn("#7a4a2b", night_svg)

        # Steam animations must go straight up (translateY only, zero scaleX/translateX drift)
        steam_blocks = re.findall(r"@keyframes\s+(?:steamRise|steamPuff)\s*\{\{?(.*?)\}\}", night_svg, re.S)
        # Extract from <style> block cleanly
        style_section = night_svg[night_svg.index("<style>") : night_svg.index("</style>")]
        for name in ("steamRise", "steamPuff"):
            m = re.search(rf"@keyframes\s+{name}\s*\{{(.*?)\n\s*\}}", style_section, re.S)
            self.assertIsNotNone(m, f"Missing @keyframes {name}")
            block = m.group(1)  # type: ignore[union-attr]
            self.assertNotIn("scaleX", block)
            self.assertNotIn("translateX", block)
            self.assertIn("translateY", block)

    def test_day_night_schedule_switches_window_and_desk_lamp_cleanly(self) -> None:
        # Asia/Dhaka = UTC+6: 02:00 UTC -> 08:00 AM (day); 13:00 UTC -> 07:00 PM (night)
        self.assertFalse(resolve_is_daytime("Asia/Dhaka", "auto", datetime(2026, 11, 27, 1, 59, tzinfo=timezone.utc)))
        self.assertTrue(resolve_is_daytime("Asia/Dhaka", "auto", datetime(2026, 11, 27, 2, 0, tzinfo=timezone.utc)))
        self.assertTrue(resolve_is_daytime("Asia/Dhaka", "auto", datetime(2026, 11, 27, 12, 59, tzinfo=timezone.utc)))
        self.assertFalse(resolve_is_daytime("Asia/Dhaka", "auto", datetime(2026, 11, 27, 13, 0, tzinfo=timezone.utc)))

        day_svg = build_workspace_svg(self.payload, self.config, theme="day")
        night_svg = build_workspace_svg(self.payload, self.config, theme="night")
        validate_svg_document(day_svg)
        validate_svg_document(night_svg)

        # Day: lamp glow cone element omitted (light off), sunny sky + sun + clouds + sunbeam rendered
        self.assertNotIn('<polygon class="lamp-glow-cone"', day_svg)
        self.assertIn('<polygon class="day-sunbeam"', day_svg)
        self.assertIn('fill="#4ca8f5"', day_svg)
        self.assertIn('fill="#ffd94a"', day_svg)
        self.assertIn('<g class="cloud-drift-1">', day_svg)
        self.assertIn('<g class="cloud-drift-2">', day_svg)
        self.assertNotIn('<line class="shooting-star-1"', day_svg)
        self.assertNotIn("workspace-day-layer", day_svg)

        # Night: lamp glow cone element present (light on), sunbeam omitted, dark night sky + moon + shooting stars
        self.assertIn('<polygon class="lamp-glow-cone"', night_svg)
        self.assertNotIn('<polygon class="day-sunbeam"', night_svg)
        self.assertIn('fill="#0a1a39"', night_svg)
        self.assertIn('<line class="shooting-star-1"', night_svg)
        self.assertNotIn('<g class="cloud-drift-1">', night_svg)
        self.assertNotIn("workspace-night-layer", night_svg)

        # <clipPath id="win-sky-clip"> lives inside <defs> and cat tail pivots continuously around its root
        self.assertLess(day_svg.index('id="win-sky-clip"'), day_svg.index("</defs>"))

        # Standalone visitor-timezone HTML embeds both scenes & switches by visitor browser local hour (8 AM - 7 PM)
        standalone_html = build_standalone_workspace_html(day_svg, night_svg, "Eshtiaq-a")
        self.assertIn('<template id="tpl-day">', standalone_html)
        self.assertIn('<template id="tpl-night">', standalone_html)
        self.assertIn("now.getHours()", standalone_html)
        self.assertIn("hour >= 8 && hour < 19", standalone_html)
        self.assertIn('href="city.html"', standalone_html)
        self.assertIn('href="index.html"', standalone_html)
        self.assertIn("transform-box: fill-box;", day_svg)
        self.assertIn("transform-origin: 100% 50%;", day_svg)

    def test_auto_theme_bakes_dual_layers_without_dark_mode_override(self) -> None:
        """auto must embed both skies on 08:00-19:00 Asia/Dhaka cycle and never force night via dark mode."""
        night_now = datetime(2026, 12, 3, 17, 0, tzinfo=timezone.utc)  # 23:00 Asia/Dhaka
        day_now = datetime(2026, 12, 3, 5, 0, tzinfo=timezone.utc)  # 11:00 Asia/Dhaka

        self.assertFalse(resolve_is_daytime("Asia/Dhaka", "auto", night_now))
        self.assertTrue(resolve_is_daytime("Asia/Dhaka", "auto", day_now))
        self.assertGreaterEqual(theme_cycle_offset_sec("Asia/Dhaka", night_now), 11 * 3600)

        auto_night = build_workspace_svg(self.payload, self.config, theme="auto", now=night_now)
        auto_day = build_workspace_svg(self.payload, self.config, theme="auto", now=day_now)
        validate_svg_document(auto_night)
        validate_svg_document(auto_day)

        for svg in (auto_night, auto_day):
            self.assertIn('class="workspace-day-layer"', svg)
            self.assertIn('class="workspace-night-layer"', svg)
            self.assertIn("workspaceDayCycle", svg)
            self.assertIn("workspaceNightCycle", svg)
            self.assertIn("45.833%", svg)
            self.assertNotIn("prefers-color-scheme: dark", svg)
            self.assertIn('<polygon class="day-sunbeam"', svg)
            self.assertIn('<polygon class="lamp-glow-cone"', svg)
            self.assertIn('<g class="cloud-drift-1">', svg)
            self.assertIn('<line class="shooting-star-1"', svg)

        self.assertIn("animation-delay:", auto_night)
        self.assertIn("opacity: 0;", auto_night)  # day layer static opacity at night
        self.assertIn("opacity: 1;", auto_night)  # night layer static opacity at night

    def test_large_commit_history_stays_under_svg_size_budget(self) -> None:
        """Even with 800+ commits, workspace.svg caps displayed roll and stays under MAX_SVG_BYTES."""
        commits = [
            {
                "repository_id": 1,
                "repository_name": f"repo-{i % 5}",
                "commit_sha": f"{i:040x}",
                "commit_message": f"feat: commit number {i} with a reasonably descriptive message",
                "author_name": "Eshtiaq Ahmad",
                "author_login": "Eshtiaq-a",
                "committed_at": f"2026-12-{(i % 28) + 1:02d}T{(i % 24):02d}:00:00Z",
                "commit_url": f"https://github.com/Eshtiaq-a/repo-{i % 5}/commit/{i:040x}",
                "branch_names": ["main"],
            }
            for i in range(850)
        ]
        payload = {
            "schema_version": "1.0.0",
            "generated_at": "2026-12-28T00:00:00Z",
            "username": "Eshtiaq-a",
            "total_unique_commits": len(commits),
            "repositories_processed": 5,
            "branches_processed": 5,
            "collection_warnings": [],
            "is_sample_data": False,
            "commits": commits,
        }
        svg = build_workspace_svg(payload, self.config)
        validate_svg_document(svg)
        self.assertIn("CAST: 850 COMMITS  •  5 REPOS", svg)

    def test_credit_sequence_displays_newest_commits_first_and_filters_bot_sync_noise(self) -> None:
        payload = {
            "schema_version": "1.0.0",
            "generated_at": "2026-12-08T00:00:00Z",
            "username": "Eshtiaq-a",
            "is_sample_data": False,
            "commits": [
                {
                    "repository_id": 1,
                    "repository_name": "older-repo",
                    "commit_sha": "111",
                    "commit_message": "init: ancient commit",
                    "author_name": "Eshtiaq Ahmad",
                    "author_login": "Eshtiaq-a",
                    "committed_at": "2026-01-10T10:00:00Z",
                },
                {
                    "repository_id": 2,
                    "repository_name": "Eshtiaq-a",
                    "commit_sha": "222",
                    "commit_message": "chore: sync workspace day/night theme (day)",
                    "author_name": "github-actions[bot]",
                    "author_login": "github-actions[bot]",
                    "committed_at": "2026-12-08T04:00:00Z",
                },
                {
                    "repository_id": 3,
                    "repository_name": "fresh-repo",
                    "commit_sha": "333",
                    "commit_message": "feat: brand new feature",
                    "author_name": "Eshtiaq Ahmad",
                    "author_login": "Eshtiaq-a",
                    "committed_at": "2026-12-07T18:00:00Z",
                },
            ],
        }
        lines, _, _ = build_credit_sequence(payload)
        texts = [ln.text for ln in lines if ln.text]
        joined = "\n".join(texts)

        self.assertIn("FRESH-REPO", texts)
        self.assertIn("OLDER-REPO", texts)
        self.assertLess(texts.index("FRESH-REPO"), texts.index("OLDER-REPO"))
        self.assertNotIn("chore: sync workspace day/night theme (day)", joined)
        self.assertIn("CAST: 3 COMMITS  •  3 REPOS", joined)


if __name__ == "__main__":
    unittest.main()
