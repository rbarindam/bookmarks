import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import assistant
import main as server_mod
import manage


class ManageV2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_root = Path(self.tmp.name)
        self.orig_env = os.environ.get("BOOKMARKS_DISABLE_AI")
        os.environ["BOOKMARKS_DISABLE_AI"] = "1"
        self.orig_paths = (
            manage.ROOT_DIR,
            manage.STORAGE_DIR,
            manage.DATA_DIR,
            manage.ENTRIES_PATH,
            manage.CATALOG_JS_PATH,
            manage.THUMBNAILS_DIR,
            manage.PRIVATE_THUMBNAILS_DIR,
            manage.UNDO_DIR,
        )
        manage.ROOT_DIR = self.tmp_root
        manage.STORAGE_DIR = self.tmp_root
        manage.DATA_DIR = self.tmp_root / "data"
        manage.ENTRIES_PATH = manage.DATA_DIR / "entries.json"
        manage.CATALOG_JS_PATH = manage.DATA_DIR / "catalog.js"
        manage.THUMBNAILS_DIR = self.tmp_root / "assets" / "thumbnails"
        manage.PRIVATE_THUMBNAILS_DIR = manage.THUMBNAILS_DIR / ".private"
        manage.UNDO_DIR = manage.DATA_DIR / "undo"

    def tearDown(self) -> None:
        (
            manage.ROOT_DIR,
            manage.STORAGE_DIR,
            manage.DATA_DIR,
            manage.ENTRIES_PATH,
            manage.CATALOG_JS_PATH,
            manage.THUMBNAILS_DIR,
            manage.PRIVATE_THUMBNAILS_DIR,
            manage.UNDO_DIR,
        ) = self.orig_paths
        if self.orig_env is None:
            os.environ.pop("BOOKMARKS_DISABLE_AI", None)
        else:
            os.environ["BOOKMARKS_DISABLE_AI"] = self.orig_env
        self.tmp.cleanup()

    def run_cli(self, argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = manage.main(argv)
        out = buf.getvalue().strip()
        return code, (json.loads(out) if out.startswith("{") or out.startswith("[") else out)

    def test_icloud_sync_safe_writes_and_conflict_detection(self):
        import errno

        target = manage.DATA_DIR / "sync_test.json"
        manage.atomic_write_text(target, '{"ok": true}\n')
        self.assertEqual(target.read_text(encoding="utf-8"), '{"ok": true}\n')
        first_mtime = target.stat().st_mtime_ns

        # Identical rewrite is a no-op (does not trigger unnecessary iCloud upload)
        manage.atomic_write_text(target, '{"ok": true}\n')
        self.assertEqual(target.stat().st_mtime_ns, first_mtime)

        # Transient EBUSY during os.replace is retried safely
        orig_replace = os.replace
        calls = {"n": 0}

        def flaky_replace(src, dst):
            calls["n"] += 1
            if calls["n"] < 3:
                raise OSError(errno.EBUSY, "Resource busy")
            return orig_replace(src, dst)

        with mock.patch.object(manage.os, "replace", side_effect=flaky_replace):
            manage.atomic_write_text(target, '{"ok": 2}\n')
        self.assertEqual(calls["n"], 3)
        self.assertEqual(target.read_text(encoding="utf-8"), '{"ok": 2}\n')

        # Evicted .icloud placeholder is detected and surfaces a clear error on timeout
        placeholder = manage.DATA_DIR / ".entries.json.icloud"
        placeholder.parent.mkdir(parents=True, exist_ok=True)
        placeholder.write_text("placeholder", encoding="utf-8")
        self.assertTrue(manage._is_icloud_dataless(manage.ENTRIES_PATH))
        with mock.patch.object(manage.shutil, "which", return_value=None):
            with self.assertRaises(manage.CatalogError):
                manage._wait_for_icloud_file(manage.ENTRIES_PATH, timeout=0.05)
        placeholder.unlink()

        # Verify warns on iCloud conflict copies
        manage.save_catalog([])
        conflict = manage.DATA_DIR / "entries 2.json"
        conflict.write_text("{}", encoding="utf-8")
        _, vres = self.run_cli(["verify"])
        self.assertTrue(vres["ok"])
        self.assertTrue(any("conflict copy" in w for w in vres["warnings"]), vres["warnings"])
        conflict.unlink()

    def test_folder_normalization_dissolves_legacy_roots(self):
        folder, warnings = manage.normalize_folder("whishlist/movies/", "movie")
        self.assertEqual(folder, "Movies")
        self.assertEqual(warnings, [])

        folder2, warnings2 = manage.normalize_folder("Wishlist/Anime/Anime/Movie", "anime-movie")
        self.assertEqual(folder2, "Anime/Movie")
        self.assertTrue(warnings2)

        folder3, _ = manage.normalize_folder("bookmarks/story/corny", "story")
        self.assertEqual(folder3, "Stories/Cheesy")

        folder4, _ = manage.normalize_folder("bookmarks/movies/porn/Sci-Fi", "video")
        self.assertEqual(folder4, "Movies/Porn/Sci-Fi")
        self.assertTrue(manage.is_nsfw_folder(folder4))

        folder5, _ = manage.normalize_folder("bookmarks/apps/productivity", "link")
        self.assertEqual(folder5, "Apps/Productivity")

        with self.assertRaises(manage.CatalogError):
            manage.normalize_folder("RandomRoot/Foo", "link")

        with self.assertRaises(manage.CatalogError):
            manage.normalize_folder("Movies/../secret", "movie")

    def test_status_labels_and_flexible_dates(self):
        self.assertEqual(manage.status_label_for_type("complete", "movie"), "Watched")
        self.assertEqual(manage.status_label_for_type("complete", "book"), "Read")
        self.assertEqual(manage.status_label_for_type("complete", "audio"), "Listened")
        self.assertEqual(manage.status_label_for_type("complete", "podcast"), "Listened")
        self.assertEqual(manage.status_label_for_type("complete", "app"), "Built")
        self.assertEqual(manage.status_label_for_type("complete", "link", "Apps/Utilities"), "Used")
        self.assertEqual(manage.status_label_for_type("in-progress", "video"), "Watching")
        self.assertEqual(manage.status_label_for_type("in-progress", "book"), "Reading")
        self.assertEqual(manage.status_label_for_type("in-progress", "podcast"), "Listening")
        self.assertEqual(manage.status_label_for_type("in-progress", "app"), "Building")
        self.assertEqual(manage.status_label_for_type("wishlisted", "app"), "To Build")
        self.assertEqual(manage.status_label_for_type("in-progress", "link", "Apps/Productivity"), "Testing")
        self.assertEqual(manage.status_label_for_type("wishlisted", "link", "Apps/Wallet"), "To Try")
        self.assertEqual(manage.status_label_for_type("wishlisted", "book"), "To Read")
        self.assertEqual(manage.status_label_for_type("wishlisted", "audio"), "To Listen")
        self.assertEqual(manage.status_label_for_type("bookmarked", "movie"), "Bookmarked")
        self.assertEqual(manage.status_label_for_type("bookmarked", "book"), "Bookmarked")
        self.assertEqual(manage.status_label_for_type("abandoned", "app"), "Abandoned")

        tz = timezone(timedelta(hours=5, minutes=30))
        ref = datetime(2026, 12, 20, 14, 0, 0, tzinfo=tz)
        self.assertTrue(manage.parse_flexible_date("2 days ago", ref).startswith("2026-12-18"))
        self.assertTrue(manage.parse_flexible_date("yesterday", ref).startswith("2026-12-19"))
        self.assertTrue(manage.parse_flexible_date("Nov 3rd", ref).startswith("2026-11-03"))
        self.assertTrue(manage.parse_flexible_date("6 Nov 2025", ref).startswith("2025-11-06"))
        self.assertTrue(manage.parse_flexible_date("2024-05-12", ref).startswith("2024-05-12"))

    def test_link_label_shortening_and_custom_links(self):
        self.assertEqual(manage.derive_link_label("https://amzn.in/d/05ObXmTs"), "amazon")
        self.assertEqual(manage.derive_link_label("https://www.amazon.in/dp/B0123456"), "amazon")
        self.assertEqual(manage.derive_link_label("https://a.co/d/abc123"), "amazon")
        self.assertEqual(manage.derive_link_label("https://www.netflix.com/title/123"), "netflix")
        self.assertEqual(manage.derive_link_label("https://youtu.be/abc123"), "youtube")
        self.assertEqual(manage.derive_link_label("https://www.flipkart.com/book/p/itm"), "flipkart")
        self.assertEqual(manage.derive_link_label("https://en.wikipedia.org/wiki/Hidden_Figures"), "wikipedia")
        self.assertEqual(manage.derive_link_label("https://shop.example.co.in/item"), "example")

        _, added = self.run_cli([
            "add", "--type", "book", "--title", "Deep Work", "--no-fetch",
        ])
        code, lnk = self.run_cli(["link", "add", added["id"], "https://amzn.in/d/05ObXmTs", "--kind", "buy"])
        self.assertEqual(code, 0)
        self.assertEqual(lnk["links"][0]["label"], "amazon")
        self.assertEqual(lnk["links"][0]["url"], "https://amzn.in/d/05ObXmTs")
        self.assertEqual(lnk["links"][0]["kind"], "buy")

        code, rm = self.run_cli(["link", "remove", added["id"], "amazon"])
        self.assertEqual(code, 0)
        self.assertEqual(rm["links"], [])

    def test_clean_summary_never_cuts_mid_word(self):
        long_text = (
            "Hidden Figures is a 2016 American biographical drama film directed by Theodore Melfi. "
            "It is loosely based on the 2016 book by Margot Lee Shetterly. "
            "It follows three female African-American mathematicians, Katherine Goble Johnson, "
            "Dorothy Vaughan, and Mary Jackson, who worked at NASA during the Space Race."
        )
        res = manage.clean_summary(long_text, max_len=160)
        self.assertTrue(res.endswith("."), msg=f"Unexpected ending: {res!r}")
        self.assertLessEqual(len(res), 160)

        # Missing space after period fixed
        smashed = "Great index instruments.Wharton professor explains returns clearly."
        self.assertIn("instruments. Wharton", manage.clean_summary(smashed, max_len=200))

        # Single very long clause still never cuts mid-word and drops dangling words
        one_long = "A story about " + " ".join(["amazing"] * 25) + " during the Space Race"
        res2 = manage.clean_summary(one_long, max_len=80)
        self.assertTrue(res2.endswith("…"))
        self.assertFalse(res2.endswith("during…"))

    def test_status_history_chronological_and_editable(self):
        _, added = self.run_cli([
            "add", "--type", "movie", "--title", "Arrival", "--year", "2016",
            "--status", "wishlisted", "--date", "2026-10-01", "--no-fetch",
        ])
        self.run_cli(["status", added["id"], "watched", "--date", "2026-11-03", "--note", "Theater"])
        _, item = self.run_cli(["get", added["id"]])
        self.assertEqual(item["status"], "complete")
        self.assertTrue(item["status_updated_at"].startswith("2026-11-03"))
        self.assertEqual(len(item["status_history"]), 2)

        # Backfill an earlier in-progress date — stays sorted chronologically
        self.run_cli(["history", added["id"], "--add", "watching", "--date", "2026-10-20"])
        _, item2 = self.run_cli(["get", added["id"]])
        self.assertEqual([e["status"] for e in item2["status_history"]], ["wishlisted", "in-progress", "complete"])
        self.assertEqual(item2["status"], "complete")

        # Edit latest entry date
        self.run_cli(["history", added["id"], "--edit-index", "2", "--date", "2026-11-05"])
        _, item3 = self.run_cli(["get", added["id"]])
        self.assertTrue(item3["status_updated_at"].startswith("2026-11-05"))

        # Delete entry
        self.run_cli(["history", added["id"], "--delete-index", "1"])
        _, item4 = self.run_cli(["get", added["id"]])
        self.assertEqual(len(item4["status_history"]), 2)

        # Backdating a status on a freshly added item (only unnoted wishlisted placeholder)
        _, fresh = self.run_cli(["add", "--type", "movie", "--title", "Tenet", "--no-fetch"])
        self.run_cli(["status", fresh["id"], "watched", "--date", "2 days ago"])
        _, fresh_after = self.run_cli(["get", fresh["id"]])
        self.assertEqual(fresh_after["status"], "complete")
        expected_day = (datetime.now().astimezone() - timedelta(days=2)).strftime("%Y-%m-%d")
        self.assertTrue(fresh_after["status_updated_at"].startswith(expected_day))

    def test_url_normalization_and_dedupe(self):
        _, k1 = manage.normalize_url("https://www.example.com/story/?utm_source=x&id=42&fbclid=abc#top")
        _, k2 = manage.normalize_url("http://example.com/story?id=42")
        self.assertEqual(k1, k2)

        _, y1 = manage.normalize_url("https://youtu.be/dQw4w9WgXcQ?si=12345")
        _, y2 = manage.normalize_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ&feature=share")
        self.assertEqual(y1, y2)

        code, res1 = self.run_cli([
            "add", "--type", "story", "--folder", "Stories/Cheesy",
            "--title", "Warm Story", "--url", "https://www.example.com/story/?utm_source=x&id=7",
            "--no-fetch",
        ])
        self.assertEqual(code, 0)
        self.assertEqual(res1["status"], "created")

        raw_json_1 = manage.ENTRIES_PATH.read_bytes()
        raw_js_1 = manage.CATALOG_JS_PATH.read_bytes()

        code, res2 = self.run_cli([
            "add", "--type", "story", "--folder", "Stories/Cheesy",
            "--title", "Warm Story", "--url", "http://example.com/story?id=7#frag",
            "--no-fetch",
        ])
        self.assertEqual(code, 0)
        self.assertEqual(res2["status"], "unchanged")
        self.assertEqual(manage.ENTRIES_PATH.read_bytes(), raw_json_1)
        self.assertEqual(manage.CATALOG_JS_PATH.read_bytes(), raw_js_1)

    def test_dynamic_franchise_grouping_organize_and_undo(self):
        _, r1 = self.run_cli([
            "add", "--type", "anime", "--folder", "Anime",
            "--title", "Monogatari First", "--franchise", "Monogatari", "--no-fetch",
        ])
        self.assertEqual(r1["folder"], "Anime")

        _, r2 = self.run_cli([
            "add", "--type", "anime", "--folder", "Anime",
            "--title", "Monogatari Second", "--franchise", "Monogatari", "--no-fetch",
        ])
        self.assertEqual(r2["folder"], "Anime/Monogatari")

        self.run_cli(["remove", r2["id"], "--keep-empty-parent"])
        _, org = self.run_cli(["organize"])
        self.assertEqual(len(org["moved"]), 1)
        _, first_collapsed = self.run_cli(["get", r1["id"]])
        self.assertEqual(first_collapsed["folder"], "Anime")

        # Undo organize + remove restores both entries and thumbnail!
        self.run_cli(["undo"])
        self.run_cli(["undo"])
        _, items_restored = self.run_cli(["list", "--json"])
        self.assertEqual(len(items_restored), 2)
        for it in items_restored:
            self.assertTrue((self.tmp_root / it["thumbnail"]).exists())

    def test_migrate_v1_to_v2(self):
        v1 = {
            "version": 1,
            "items": [
                {
                    "id": "m1",
                    "title": "Hidden Figures",
                    "type": "movie",
                    "folder": "Wishlist/Movie",
                    "status": "watched",
                    "notes": "Watched on Nov 3rd",
                    "thumbnail": "assets/thumbnails/m1.svg",
                    "added_at": "2026-12-20T00:33:41+05:30",
                    "updated_at": "2026-12-20T00:33:41+05:30",
                },
                {
                    "id": "v1",
                    "title": "Cool Video",
                    "type": "video",
                    "folder": "Bookmarks/Videos/Tech",
                    "status": "rewatch",
                    "notes": "",
                    "thumbnail": "assets/thumbnails/v1.svg",
                    "added_at": "2026-12-19T12:00:00+05:30",
                    "updated_at": "2026-12-19T12:00:00+05:30",
                },
            ],
        }
        manage.DATA_DIR.mkdir(parents=True, exist_ok=True)
        manage.ENTRIES_PATH.write_text(json.dumps(v1), encoding="utf-8")
        res = manage.migrate_v2()
        self.assertEqual(res["status"], "migrated")
        data = manage.load_catalog()
        self.assertEqual(data["version"], 2)
        by_id = {it["id"]: it for it in data["items"]}
        self.assertEqual(by_id["m1"]["folder"], "Movies")
        self.assertEqual(by_id["m1"]["status"], "complete")
        self.assertTrue(by_id["m1"]["status_updated_at"].startswith("2026-11-03"))
        self.assertEqual(by_id["m1"]["links"], [])
        self.assertEqual(by_id["v1"]["folder"], "Videos/Tech")
        self.assertEqual(by_id["v1"]["status"], "bookmarked")

    def test_assistant_context_scoping_and_bulk_delete_confirmation(self):
        _, yt1 = self.run_cli(["add", "--url", "https://www.youtube.com/watch?v=aaaa1111111", "--title", "YT One", "--no-fetch"])
        _, yt2 = self.run_cli(["add", "--url", "https://www.youtube.com/watch?v=bbbb2222222", "--title", "YT Two", "--no-fetch"])
        _, mv1 = self.run_cli(["add", "--type", "movie", "--title", "Hidden Figures", "--year", "2016", "--no-fetch"])

        # Filtered YouTube videos + "remove these" -> confirmation gate ONLY for yt1, yt2 (keeps mv1!)
        res = assistant.execute_prompt(
            "remove these",
            context={"tag_filter": "youtube", "visible_ids": [yt1["id"], yt2["id"]]},
        )
        self.assertEqual(res["status"], "confirm_required")
        self.assertEqual(res["count"], 2)
        res_confirm = assistant.execute_prompt("", confirm_token=res["confirm_token"])
        self.assertEqual(res_confirm["status"], "executed")
        _, left = self.run_cli(["list", "--json"])
        self.assertEqual([i["id"] for i in left], [mv1["id"]])

        # Modal context + "add amazon link https://amzn.in/d/05ObXmTs" -> shortens label to "amazon"
        res_lnk = assistant.execute_prompt(
            "add amazon link https://amzn.in/d/05ObXmTs",
            context={"modal_item_id": mv1["id"]},
        )
        self.assertEqual(res_lnk["status"], "executed")
        self.assertEqual(res_lnk["skill"], "add_link")
        _, mv_after = self.run_cli(["get", mv1["id"]])
        self.assertEqual(mv_after["links"][0]["label"], "amazon")

        # Typo "reogranize" runs organize cleanly
        res_org = assistant.execute_prompt("reogranize", context={})
        self.assertEqual(res_org["skill"], "organize")
        self.assertEqual(res_org["status"], "executed")

    def test_add_args_grounding_prevents_hallucinations(self):
        prompt = (
            "add an app wishlist Job Hunt\n"
            "A tool, a tracker for job hunts. Jobs connected, progress, expired. "
            "HR name and contacts, etc. Text/Json db with HTML UI."
        )
        noisy_llm = {
            "title": "this Job Hunt A tool, a tracker for job hunts. Jobs connected, progress, expired.",
            "type": "app",
            "status": "wishlisted",
            "year": 1936,
            "rating": 8.5,
            "summary": "A tool, a tracker for job hunts. Jobs connected, progress, expired. HR name and contacts, etc. Text/Json db with HTML UI.",
            "notes": "A tool, a tracker for job hunts. Jobs connected, progress, expired.",
            "flow": "A -> B -> C",
            "stack": "Text/Json db with HTML UI",
        }
        argv = assistant._build_add_args(prompt, noisy_llm, [], None)
        self.assertEqual(argv[argv.index("--title") + 1], "Job Hunt")
        self.assertEqual(argv[argv.index("--type") + 1], "app")
        self.assertNotIn("--year", argv)
        self.assertNotIn("--rating", argv)
        self.assertNotIn("--flow", argv)
        self.assertNotIn("--notes", argv)
        self.assertEqual(argv[argv.index("--stack") + 1], "Text,Json db,HTML UI")
        self.assertTrue(manage._is_placeholder_flow("A -> B -> C"))
        self.assertFalse(manage._is_placeholder_flow("Job Entries -> Tracker -> HTML UI"))

        # Quoted title + "bookmark" must NOT misroute an app idea into Books
        inv_prompt = (
            'add to bookmark an app that I want to build as follows -\n'
            '"Home Inventory"\n'
            'Track household items, expiry dates, and voice dictation.'
        )
        inv_llm = {
            "title": "",
            "type": "app",
            "folder": "Books",
            "status": "wishlisted",
            "date_text": "2 days ago",
            "summary": "Home Inventory tracks household items, expiry dates, and voice dictation.",
        }
        argv2 = assistant._build_add_args(inv_prompt, inv_llm, [], None)
        self.assertEqual(argv2[argv2.index("--title") + 1], "Home Inventory")
        self.assertNotIn("--folder", argv2)
        self.assertNotIn("--date", argv2)

    def test_candidate_matching_never_hits_random_stopwords(self):
        self.run_cli(["add", "--type", "video", "--title", "China is About to Pull Off Something HUGE on Gold.", "--no-fetch"])
        self.run_cli(["add", "--type", "link", "--title", "Day Progress: Time remaining today in your menu bar", "--no-fetch"])
        items = manage.load_catalog()["items"]
        self.assertEqual(
            assistant._find_candidate_items("add spiderman brand new day, mark watched on july 31", items),
            [],
        )
        self.assertEqual(
            assistant._find_candidate_items("watched spiderman brand new day on july 31 in 3D in Bangalore M5 mall", items),
            [],
        )
        # Adding + marking watched in one sentence creates a brand-new movie without touching existing items
        res = assistant.execute_prompt("add spiderman brand new day, mark watched on july 31", context={})
        self.assertEqual(res["skill"], "add_item")
        self.assertEqual(res["status"], "executed")
        _, all_items = self.run_cli(["list", "--json"])
        self.assertEqual(len(all_items), 3)
        spidey = next(i for i in all_items if "spiderman" in i["title"].lower() or "spider-man" in i["title"].lower())
        self.assertEqual(spidey["type"], "movie")
        self.assertEqual(spidey["status"], "complete")
        self.assertTrue(spidey["status_updated_at"].startswith("2026-07-31"))

    def test_edit_title_fallback_preserves_quoted_title_with_symbols(self):
        _, item = self.run_cli(["add", "--type", "video", "--title", "View Video", "--no-fetch"])
        res = assistant.execute_prompt(
            'change title to "# Sample Title (with parens & #tag)"',
            context={"modal_item_id": item["id"]},
        )
        self.assertEqual(res["skill"], "edit_item")
        self.assertEqual(res["status"], "executed")
        _, updated = self.run_cli(["get", item["id"]])
        self.assertEqual(updated["title"], "# Sample Title (with parens & #tag)")

    def test_server_path_and_origin_security(self):
        handler = object.__new__(server_mod.CatalogRequestHandler)
        self.assertTrue(handler._is_allowed_relpath("/"))
        self.assertTrue(handler._is_allowed_relpath("/index.html"))
        self.assertTrue(handler._is_allowed_relpath("/data/entries.json"))
        self.assertTrue(handler._is_allowed_relpath("/assets/thumbnails/test.jpg"))
        self.assertFalse(handler._is_allowed_relpath("/manage.py"))
        self.assertFalse(handler._is_allowed_relpath("/data/undo/stack.json"))
        self.assertFalse(handler._is_allowed_relpath("/bin/bookmarks-ai"))
        self.assertFalse(handler._is_allowed_relpath("/.git/config"))

        handler.directory = str(server_mod.ROOT_DIR)
        self.assertEqual(Path(handler.translate_path("/data/entries.json")), manage.ENTRIES_PATH)
        self.assertEqual(Path(handler.translate_path("/data/catalog.js?v=1")), manage.CATALOG_JS_PATH)
        self.assertEqual(
            Path(handler.translate_path("/assets/thumbnails/test.jpg")),
            (manage.THUMBNAILS_DIR / "test.jpg").resolve(),
        )
        self.assertEqual(
            Path(handler.translate_path("/assets/thumbnails/../../secret")),
            manage.THUMBNAILS_DIR / "__not_found__",
        )
        self.assertEqual(
            Path(handler.translate_path("/assets/apple-intelligence.png")),
            server_mod.ROOT_DIR / "assets" / "apple-intelligence.png",
        )

        handler.headers = {"Host": "127.0.0.1:8000", "Origin": "https://evil.example"}
        self.assertFalse(handler._is_same_origin_mutation())
        handler.headers = {"Host": "127.0.0.1:8000", "X-Bookmarks-Local": "1"}
        self.assertTrue(handler._is_same_origin_mutation())

    def test_refresh_updates_metadata_and_preserves_history_and_links(self):
        _, added = self.run_cli([
            "add", "--type", "anime", "--title", "Solo Leveling",
            "--status", "watched", "--date", "2026-11-01",
            "--notes", "Waiting for season 2",
            "--url", "https://www.crunchyroll.com/series/GDKHZEJ0K/solo-leveling",
            "--add-link", "https://amzn.in/d/05ObXmTs",
            "--no-fetch",
        ])
        fake_info = {
            "external_id": "anilist:151807",
            "image_url": "",
            "source": "anilist",
            "year": 2024,
            "rating": 8.4,
            "summary": "Sung Jinwoo levels up and uncovers the mysteries behind the System.",
            "tags": ["action", "fantasy"],
            "meta": "TV · 12 eps · Airing · Next ep 13",
            "url": "https://anilist.co/anime/151807",
        }
        with mock.patch.object(manage, "lookup_anime", return_value=fake_info):
            code, res = self.run_cli(["refresh", "--folder", "Anime", "--no-screenshot"])
        self.assertEqual(code, 0)
        self.assertEqual(res["status"], "updated")
        _, item = self.run_cli(["get", added["id"]])
        self.assertEqual(item["notes"], "Waiting for season 2")
        self.assertEqual(item["status"], "complete")
        self.assertTrue(item["status_updated_at"].startswith("2026-11-01"))
        self.assertEqual(item["links"][0]["label"], "amazon")
        self.assertEqual(item["url"], "https://www.crunchyroll.com/series/GDKHZEJ0K/solo-leveling")

    def test_apple_music_preview_and_type_inference(self):
        album_url = "https://music.apple.com/in/album/naktala-udayan-sangha/1347313970"
        track_url = "https://music.apple.com/in/album/naktala-udayan-sangha/1347313970?i=1347313975"
        us_no_cc = "https://music.apple.com/album/some-album/999888777"
        pod_url = "https://podcasts.apple.com/in/podcast/some-show/id123456"

        self.assertEqual(manage._infer_type_from_url(album_url), "audio")
        self.assertEqual(manage._infer_type_from_url(track_url), "audio")
        self.assertEqual(manage._infer_type_from_url(pod_url), "podcast")

        self.assertEqual(manage._extract_apple_music_lookup(album_url), ("in", "1347313970"))
        self.assertEqual(manage._extract_apple_music_lookup(track_url), ("in", "1347313975"))
        self.assertEqual(manage._extract_apple_music_lookup(us_no_cc), ("us", "999888777"))
        self.assertIsNone(manage._extract_apple_music_lookup("https://example.com/album/12345"))

        self.assertEqual(
            manage._apple_music_artwork_url("https://is1-ssl.mzstatic.com/image/thumb/Music123/v4/ab/cd/100x100bb.jpg", 1000),
            "https://is1-ssl.mzstatic.com/image/thumb/Music123/v4/ab/cd/1000x1000bb.jpg",
        )

        fake_itunes = {
            "resultCount": 1,
            "results": [{
                "wrapperType": "collection",
                "collectionType": "Album",
                "collectionName": "Naktala Udayan Sangha",
                "artistName": "Various Artists",
                "artworkUrl100": "https://is1-ssl.mzstatic.com/image/thumb/Music123/v4/ab/cd/100x100bb.jpg",
                "releaseDate": "2011-09-01T07:00:00Z",
                "trackCount": 17,
                "primaryGenreName": "Bengali",
            }],
        }
        with mock.patch.object(manage, "_http_json", return_value=fake_itunes):
            preview = manage.fetch_page_preview(album_url)
        self.assertEqual(preview["source"], "apple-music")
        self.assertTrue(preview["image_url"].endswith("/1000x1000bb.jpg"))
        self.assertTrue(preview["fallback_image_url"].endswith("/600x600bb.jpg"))
        self.assertEqual(preview["title"], "Naktala Udayan Sangha")
        self.assertEqual(preview["meta"], "Apple Music · Various Artists")
        self.assertEqual(preview["summary"], "Album · 2011 · 17 Songs · Bengali")

    def test_markdown_notes_starting_with_dashes_roundtrip(self):
        md_note = "- First item\n- [x] Done task\n\n## Heading\n\n**Bold** and _italic_ with `code`\n\n---"
        code, res = self.run_cli([
            "add",
            "--title", "Markdown Note Movie",
            "--type", "movie",
            "--status", "wishlisted",
            f"--notes={md_note}",
        ])
        self.assertEqual(code, 0)
        item_id = res["id"]
        data = json.loads(manage.ENTRIES_PATH.read_text(encoding="utf-8"))
        item = next(it for it in data["items"] if it["id"] == item_id)
        self.assertEqual(item["notes"], md_note)

        updated_note = "---\n- Updated bullet\n> Quote line"
        code, _ = self.run_cli(["edit", item_id, f"--notes={updated_note}"])
        self.assertEqual(code, 0)
        data = json.loads(manage.ENTRIES_PATH.read_text(encoding="utf-8"))
        item = next(it for it in data["items"] if it["id"] == item_id)
        self.assertEqual(item["notes"], updated_note)

    def test_private_thumbnail_moves_in_and_out_with_undo(self):
        code, res = self.run_cli([
            "add",
            "--title", "Privacy Toggle Item",
            "--type", "link",
            "--url", "https://example.com/private-test",
            "--no-fetch",
        ])
        self.assertEqual(code, 0)
        item_id = res["id"]
        pub_thumb = res["thumbnail"]
        self.assertTrue(pub_thumb.startswith("assets/thumbnails/"))
        self.assertNotIn("/.private/", pub_thumb)
        self.assertTrue(manage.resolve_storage_path(pub_thumb).exists())

        # Mark private -> file moves into assets/thumbnails/.private/
        code, edit_res = self.run_cli(["edit", item_id, "--nsfw", "--browser", "Mozilla Firefox"])
        self.assertEqual(code, 0)
        priv_thumb = edit_res["thumbnail"]
        self.assertTrue(priv_thumb.startswith("assets/thumbnails/.private/"))
        self.assertFalse(manage.resolve_storage_path(pub_thumb).exists())
        self.assertTrue(manage.resolve_storage_path(priv_thumb).exists())

        items = manage.load_catalog()["items"]
        it = next(x for x in items if x["id"] == item_id)
        self.assertTrue(it["nsfw"])
        self.assertEqual(it["browser"], "firefox")

        # verify & prune recognize .private/ as valid and referenced
        vcode, vres = self.run_cli(["verify"])
        self.assertEqual(vcode, 0)
        self.assertEqual(vres["errors"], [])
        self.assertFalse(any("not in assets/thumbnails/.private/" in w for w in vres["warnings"]))

        pcode, pres = self.run_cli(["prune", "--dry-run"])
        self.assertEqual(pcode, 0)
        self.assertEqual(pres["orphans"], [])

        # Undo should move the file back to public thumbnails dir
        ures = manage.undo_last_action()
        self.assertTrue(ures["ok"])
        self.assertTrue(manage.resolve_storage_path(pub_thumb).exists())
        self.assertFalse(manage.resolve_storage_path(priv_thumb).exists())

        # Mark private again, then unmark private -> moves back out
        code, edit_res2 = self.run_cli(["edit", item_id, "--nsfw"])
        self.assertEqual(code, 0)
        self.assertTrue(edit_res2["thumbnail"].startswith("assets/thumbnails/.private/"))
        code, edit_res3 = self.run_cli(["edit", item_id, "--no-nsfw", "--clear-browser"])
        self.assertEqual(code, 0)
        self.assertNotIn("/.private/", edit_res3["thumbnail"])
        self.assertTrue(manage.resolve_storage_path(edit_res3["thumbnail"]).exists())
        it_after = next(x for x in manage.load_catalog()["items"] if x["id"] == item_id)
        self.assertFalse(it_after["nsfw"])
        self.assertEqual(it_after["browser"], "")

    def test_add_nsfw_places_thumbnail_directly_in_private_dir(self):
        code, res = self.run_cli([
            "add",
            "--title", "Direct Private Link",
            "--type", "link",
            "--url", "https://example.com/direct-priv",
            "--nsfw",
            "--browser", "firefox",
            "--no-fetch",
        ])
        self.assertEqual(code, 0)
        self.assertTrue(res["thumbnail"].startswith("assets/thumbnails/.private/"))
        self.assertTrue(manage.resolve_storage_path(res["thumbnail"]).exists())
        # Verify server allows serving assets/thumbnails/.private/...
        handler = object.__new__(server_mod.CatalogRequestHandler)
        self.assertTrue(handler._is_allowed_relpath("/" + res["thumbnail"]))

    def test_open_url_in_browser_validation_and_launch(self):
        fake_browsers = [{"id": "firefox", "label": "Firefox", "path": "/Applications/Firefox.app"}]
        with mock.patch.object(server_mod, "detect_installed_browsers", return_value=fake_browsers):
            ok, err = server_mod.open_url_in_browser("javascript:alert(1)", "firefox")
            self.assertFalse(ok)
            self.assertIn("http", err["error"].lower())

            ok, err = server_mod.open_url_in_browser("https://example.com", "nonexistent")
            self.assertFalse(ok)
            self.assertIn("not installed", err["error"].lower())

            with mock.patch.object(server_mod.subprocess, "Popen") as mock_popen:
                ok, res = server_mod.open_url_in_browser("https://example.com/page", "firefox")
                self.assertTrue(ok)
                self.assertEqual(res["browser"], "firefox")
                mock_popen.assert_called_once()
                args = mock_popen.call_args[0][0]
                self.assertEqual(args, ["open", "-a", "/Applications/Firefox.app", "--", "https://example.com/page"])


if __name__ == "__main__":
    unittest.main()
