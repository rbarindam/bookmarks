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

import main as server_mod
import manage


class ManageV2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_root = Path(self.tmp.name)
        self.orig_paths = (
            manage.ROOT_DIR,
            manage.STORAGE_DIR,
            manage.DATA_DIR,
            manage.ENTRIES_PATH,
            manage.CATALOG_JS_PATH,
            manage.THUMBNAILS_DIR,
            manage.PRIVATE_THUMBNAILS_DIR,
            manage.TRASH_THUMBNAILS_DIR,
            manage.UNDO_DIR,
        )
        manage.ROOT_DIR = self.tmp_root
        manage.STORAGE_DIR = self.tmp_root
        manage.DATA_DIR = self.tmp_root / "data"
        manage.ENTRIES_PATH = manage.DATA_DIR / "entries.json"
        manage.CATALOG_JS_PATH = manage.DATA_DIR / "catalog.js"
        manage.THUMBNAILS_DIR = self.tmp_root / "assets" / "thumbnails"
        manage.PRIVATE_THUMBNAILS_DIR = manage.THUMBNAILS_DIR / ".private"
        manage.TRASH_THUMBNAILS_DIR = manage.THUMBNAILS_DIR / ".trash"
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
            manage.TRASH_THUMBNAILS_DIR,
            manage.UNDO_DIR,
        ) = self.orig_paths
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

        folder4, _ = manage.normalize_folder("bookmarks/movies/adult/Sci-Fi", "video")
        self.assertEqual(folder4, f"Movies/{manage._LEGACY_ADULT_SEG.title()}/Sci-Fi")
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
        self.assertEqual(by_id["v1"]["folder"], "Videos/Tech")
        self.assertEqual(by_id["v1"]["status"], "bookmarked")

    def test_undo_and_redo_round_trip(self):
        _, mv1 = self.run_cli(["add", "--type", "movie", "--title", "Dune", "--year", "2021", "--no-fetch"])
        _, mv2 = self.run_cli(["add", "--type", "movie", "--title", "Arrival", "--year", "2016", "--no-fetch"])

        rem = manage.remove_items_by_ids([mv1["id"]])
        self.assertTrue(rem["ok"])
        self.assertTrue(rem["undo"]["available"])
        self.assertFalse(rem["undo"]["redo"]["available"])
        self.assertEqual([i["id"] for i in manage.load_catalog()["items"]], [mv2["id"]])

        undone = manage.undo_last_action()
        self.assertTrue(undone["ok"])
        self.assertEqual(undone["status"], "undone")
        self.assertTrue(undone["undo"]["redo"]["available"])
        ids_after_undo = sorted(i["id"] for i in manage.load_catalog()["items"])
        self.assertEqual(ids_after_undo, sorted([mv1["id"], mv2["id"]]))

        redone = manage.redo_last_action()
        self.assertTrue(redone["ok"])
        self.assertEqual(redone["status"], "redone")
        self.assertFalse(redone["undo"]["redo"]["available"])
        self.assertEqual([i["id"] for i in manage.load_catalog()["items"]], [mv2["id"]])

        # Undo again, then perform a new mutation -> redo stack clears
        self.assertTrue(manage.undo_last_action()["ok"])
        self.assertTrue(manage.get_undo_info()["redo"]["available"])
        manage.set_status_by_ids([mv2["id"]], "complete")
        self.assertFalse(manage.get_undo_info()["redo"]["available"])

    def test_server_path_and_origin_security(self):
        handler = object.__new__(server_mod.CatalogRequestHandler)
        self.assertTrue(handler._is_allowed_relpath("/"))
        self.assertTrue(handler._is_allowed_relpath("/index.html"))
        self.assertTrue(handler._is_allowed_relpath("/data/entries.json"))
        self.assertTrue(handler._is_allowed_relpath("/assets/thumbnails/test.jpg"))
        self.assertFalse(handler._is_allowed_relpath("/manage.py"))
        self.assertFalse(handler._is_allowed_relpath("/data/undo/stack.json"))
        self.assertFalse(handler._is_allowed_relpath("/bin/bookmarks-auth"))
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

    def test_roman_and_duration_helpers(self):
        self.assertEqual(manage.int_to_roman(12), "xii")
        self.assertEqual(manage.int_to_roman(24), "xxiv")
        self.assertEqual(manage.int_to_roman(49), "xlix")
        self.assertEqual(manage.parse_roman_or_int("XII"), 12)
        self.assertEqual(manage.parse_roman_or_int("xxiv"), 24)
        self.assertEqual(manage.parse_roman_or_int("18"), 18)
        self.assertEqual(manage.parse_roman_or_int("0", allow_zero=True), 0)
        with self.assertRaises(manage.CatalogError):
            manage.parse_roman_or_int("abc")

        self.assertEqual(manage.parse_duration_to_seconds("12:45"), 765)
        self.assertEqual(manage.parse_duration_to_seconds("1:05:30"), 3930)
        self.assertEqual(manage.parse_duration_to_seconds("PT1H2M5S"), 3725)
        self.assertEqual(manage.parse_duration_to_seconds("1 hr 46 min"), 6360)
        self.assertEqual(manage.format_seconds_clock(765), "12:45")
        self.assertEqual(manage.format_seconds_clock(3930), "1:05:30")

    def test_progress_tracking_and_merge_preserves_user_values(self):
        # Movie / video time tracking
        _, mv = self.run_cli(["add", "--type", "movie", "--title", "Hidden Figures", "--no-fetch"])
        res = manage.update_item_progress(mv["id"], {"current_seconds": "45:10", "total_seconds": "2:07:00"})
        self.assertTrue(res["ok"])
        self.assertEqual(res["progress"], {"kind": "time", "current_seconds": 2710, "total_seconds": 7620})

        # Auto-fetch merge does NOT overwrite existing total_seconds
        item = next(x for x in manage.load_catalog()["items"] if x["id"] == mv["id"])
        self.assertFalse(manage.merge_fetched_progress(item, {"duration_seconds": 9999}))
        self.assertEqual(item["progress"]["total_seconds"], 7620)

        # Series multi-season tracking
        _, sr = self.run_cli(["add", "--type", "series", "--title", "The Twilight Zone", "--no-fetch"])
        res_s = manage.update_item_progress(sr["id"], {
            "current_season": 1,
            "current_episode": 7,
            "seasons": [{"season": 1, "episodes": 36}, {"season": 2, "episodes": 29}],
        })
        self.assertEqual(res_s["progress"]["current_episode"], 7)
        self.assertEqual(len(res_s["progress"]["seasons"]), 2)
        item_sr = next(x for x in manage.load_catalog()["items"] if x["id"] == sr["id"])
        # Adding a newly aired season preserves user progress
        self.assertTrue(manage.merge_fetched_progress(item_sr, {"seasons": [
            {"season": 1, "episodes": 36},
            {"season": 2, "episodes": 29},
            {"season": 3, "episodes": 37},
        ]}))
        self.assertEqual(len(item_sr["progress"]["seasons"]), 3)
        self.assertEqual(item_sr["progress"]["current_episode"], 7)
        self.assertEqual(item_sr["progress"]["seasons"][0]["watched_episodes"], 7)

        # Book dual-set pages (Roman preface + main pages)
        _, bk = self.run_cli(["add", "--type", "book", "--title", "Thinking Fast and Slow", "--no-fetch"])
        res_b = manage.update_item_progress(bk["id"], {
            "current_preface": "xii",
            "total_preface": "xxiv",
            "current_page": 42,
            "total_pages": 499,
        })
        self.assertEqual(res_b["progress"], {
            "kind": "pages",
            "current_preface": 12,
            "total_preface": 24,
            "current_page": 42,
            "total_pages": 499,
        })

    def test_folder_meta_and_migrate_v3(self):
        manage.save_catalog([
            {
                "id": "bk-1",
                "title": "Random Walk",
                "type": "book",
                "folder": "Books",
                "status": "in-progress",
                "meta": "Burton Malkiel · 440p",
                "thumbnail": "assets/thumbnails/bk-1.svg",
                "added_at": "2026-12-20T00:00:00+05:30",
                "updated_at": "2026-12-20T00:00:00+05:30",
            },
            {
                "id": "an-1",
                "title": "Plunderer",
                "type": "anime",
                "folder": "Anime",
                "status": "wishlisted",
                "meta": "TV · 24 eps · Finished",
                "thumbnail": "assets/thumbnails/an-1.svg",
                "added_at": "2026-12-20T00:00:00+05:30",
                "updated_at": "2026-12-20T00:00:00+05:30",
            },
        ], version=2)
        res = manage.migrate_v3()
        self.assertEqual(res["status"], "migrated")
        cat = manage.load_catalog()
        self.assertEqual(cat["version"], 3)
        by_id = {x["id"]: x for x in cat["items"]}
        self.assertEqual(by_id["bk-1"]["progress"]["total_pages"], 440)
        self.assertEqual(by_id["an-1"]["progress"]["seasons"], [{"season": 1, "episodes": 24}])

        fm = manage.set_folder_description("Books", "My curated reading list.")
        self.assertTrue(fm["ok"])
        # save_catalog without explicit folder_meta preserves it!
        manage.save_catalog(cat["items"], version=3)
        self.assertEqual(manage.load_catalog()["folder_meta"]["Books"]["description"], "My curated reading list.")

    def test_app_splash_styles_and_add_uses_splash(self):
        self.assertGreaterEqual(len(manage.APP_SPLASH_STYLES), 10)
        self.assertLessEqual(len(manage.APP_SPLASH_STYLES), 15)
        for style in manage.APP_SPLASH_STYLES:
            raw, sid = manage.render_app_splash_svg("Focus & Flow <2>", style_id=style["id"])
            self.assertEqual(sid, style["id"])
            root = ET.fromstring(raw.decode("utf-8"))
            self.assertTrue(root.tag.endswith("svg"))
            text = raw.decode("utf-8")
            self.assertIn("Focus &amp; Flow", text)
            self.assertIn("APP IDEA", text)

        _, app_res = self.run_cli(["add", "--type", "app", "--title", "Habit Studio", "--no-fetch"])
        self.assertEqual(app_res["status"], "created")
        item = next(x for x in manage.load_catalog()["items"] if x["id"] == app_res["id"])
        self.assertEqual(item["thumbnail_kind"], "splash")
        self.assertEqual(item["thumbnail_source"], "splash-screen")
        self.assertEqual(item["aspect"], "landscape")
        self.assertIsNone(item.get("diagram_spec"))
        self.assertTrue(manage.resolve_storage_path(item["thumbnail"]).exists())

    def test_per_season_progress_out_of_order(self):
        _, an = self.run_cli(["add", "--type", "anime", "--title", "Jujutsu Kaisen", "--no-fetch"])
        # Seed 3 seasons (S3 with unknown episode count)
        manage.update_item_progress(an["id"], {
            "seasons": [
                {"season": 1, "episodes": 24, "title": "Season 1"},
                {"season": 2, "episodes": 23, "title": "Hidden Inventory / Shibuya"},
                {"season": 3, "episodes": None, "title": "Culling Game"},
            ],
            "current_season": 2,
            "current_episode": 23,
        })
        cat_item = next(x for x in manage.load_catalog()["items"] if x["id"] == an["id"])
        seasons = {s["season"]: s for s in cat_item["progress"]["seasons"]}
        self.assertNotIn("watched_episodes", seasons[1])
        self.assertFalse(seasons[1].get("completed", False))
        self.assertEqual(seasons[2]["watched_episodes"], 23)
        self.assertTrue(seasons[2]["completed"])

        # Switch to Season 1 without specifying episode — loads 0, keeps S2 complete
        res_s1 = manage.update_item_progress(an["id"], {"current_season": 1})
        self.assertEqual(res_s1["progress"]["current_season"], 1)
        self.assertEqual(res_s1["progress"]["current_episode"], 0)
        seasons = {s["season"]: s for s in res_s1["progress"]["seasons"]}
        self.assertEqual(seasons[2]["watched_episodes"], 23)
        self.assertTrue(seasons[2]["completed"])

        # Watch 5 episodes of Season 1, then switch back to Season 2
        manage.update_item_progress(an["id"], {"current_season": 1, "current_episode": 5})
        res_back = manage.update_item_progress(an["id"], {"current_season": 2})
        self.assertEqual(res_back["progress"]["current_episode"], 23)
        seasons = {s["season"]: s for s in res_back["progress"]["seasons"]}
        self.assertEqual(seasons[1]["watched_episodes"], 5)
        self.assertFalse(seasons[1].get("completed", False))
        self.assertEqual(seasons[2]["watched_episodes"], 23)
        self.assertTrue(seasons[2]["completed"])

        # Updating season metadata preserves per-season progress
        res_meta = manage.update_item_progress(an["id"], {
            "seasons": [
                {"season": 1, "episodes": 24, "title": "S1 Renamed", "manual": True},
                {"season": 2, "episodes": 23, "title": "S2 Shibuya", "manual": True},
                {"season": 3, "episodes": None, "title": "Culling Game", "manual": True},
            ],
            "current_season": 2,
        })
        seasons = {s["season"]: s for s in res_meta["progress"]["seasons"]}
        self.assertEqual(seasons[1]["watched_episodes"], 5)
        self.assertEqual(seasons[2]["watched_episodes"], 23)
        self.assertTrue(seasons[2]["completed"])

        # CLI --mark-complete / --mark-unwatched works even when episode count is unknown
        _, cli_done = self.run_cli(["progress", an["id"], "--season", "3", "--mark-complete"])
        seasons = {s["season"]: s for s in cli_done["progress"]["seasons"]}
        self.assertTrue(seasons[3]["completed"])
        self.assertEqual(seasons[1]["watched_episodes"], 5)
        self.assertEqual(seasons[2]["watched_episodes"], 23)

        _, cli_reset = self.run_cli(["progress", an["id"], "--season", "3", "--mark-unwatched"])
        seasons = {s["season"]: s for s in cli_reset["progress"]["seasons"]}
        self.assertFalse(seasons[3].get("completed", False))
        self.assertEqual(seasons[1]["watched_episodes"], 5)
        self.assertEqual(seasons[2]["watched_episodes"], 23)

        # Auto-fetch merge preserves per-season watched_episodes & completed
        cat_item = next(x for x in manage.load_catalog()["items"] if x["id"] == an["id"])
        self.assertTrue(manage.merge_fetched_progress(cat_item, {"seasons": [
            {"season": 1, "episodes": 24},
            {"season": 2, "episodes": 23},
            {"season": 3, "episodes": 12},
            {"season": 4, "episodes": 12},
        ]}))
        seasons = {s["season"]: s for s in cat_item["progress"]["seasons"]}
        self.assertEqual(seasons[1]["watched_episodes"], 5)
        self.assertEqual(seasons[2]["watched_episodes"], 23)
        self.assertTrue(seasons[2]["completed"])
        self.assertIn(4, seasons)

    def test_refresh_complete_series_new_episode_and_new_season(self):
        # Case 1: complete show with 12 eps (no watched_episodes stored) gets a 13th ep
        show_ep = {
            "id": "show-ep-1",
            "title": "Show Ep",
            "type": "anime",
            "status": "complete",
            "status_history": [{"status": "complete", "at": "2026-12-01T10:00:00+05:30"}],
            "progress": {
                "kind": "episodes",
                "current_season": None,
                "current_episode": None,
                "seasons": [{"season": 1, "episodes": 12}],
            },
        }
        self.assertTrue(manage.merge_fetched_progress(show_ep, {
            "seasons": [{"season": 1, "episodes": 13}],
        }))
        self.assertEqual(show_ep["status"], "in-progress")
        self.assertEqual(show_ep["progress"]["current_season"], 1)
        self.assertEqual(show_ep["progress"]["current_episode"], 12)
        s1 = show_ep["progress"]["seasons"][0]
        self.assertEqual(s1["episodes"], 13)
        self.assertEqual(s1["watched_episodes"], 12)
        self.assertFalse(s1["completed"])

        # Case 2: complete show with S1 (12 eps) gets a brand new S2
        show_s2 = {
            "id": "show-s2-1",
            "title": "Show S2",
            "type": "series",
            "status": "complete",
            "status_history": [{"status": "complete", "at": "2026-12-01T10:00:00+05:30"}],
            "progress": {
                "kind": "episodes",
                "current_season": None,
                "current_episode": None,
                "seasons": [{"season": 1, "episodes": 12}],
            },
        }
        self.assertTrue(manage.merge_fetched_progress(show_s2, {
            "seasons": [
                {"season": 1, "episodes": 12},
                {"season": 2, "episodes": 10},
            ],
        }))
        self.assertEqual(show_s2["status"], "wishlisted")
        self.assertEqual(show_s2["progress"]["current_season"], 2)
        self.assertEqual(show_s2["progress"]["current_episode"], 0)
        seasons = {s["season"]: s for s in show_s2["progress"]["seasons"]}
        self.assertEqual(seasons[1]["watched_episodes"], 12)
        self.assertTrue(seasons[1]["completed"])
        self.assertFalse(seasons[2]["completed"])
        self.assertNotIn("watched_episodes", seasons[2])

    def test_new_public_lookup_sources_and_previews(self):
        # Type inference for newly recognized public domains
        self.assertEqual(manage._infer_type_from_url("https://www.dailymotion.com/video/x8abc"), "video")
        self.assertEqual(manage._infer_type_from_url("https://www.tiktok.com/@user/video/123"), "video")
        self.assertEqual(manage._infer_type_from_url("https://open.spotify.com/album/abc"), "audio")
        self.assertEqual(manage._infer_type_from_url("https://soundcloud.com/artist/track"), "audio")
        self.assertEqual(manage._infer_type_from_url("https://artist.bandcamp.com/album/demo"), "audio")
        self.assertEqual(manage._infer_type_from_url("https://apps.apple.com/us/app/test/id123456"), "app-link")

        # Merge helper preserves primary values and fills missing ones
        merged = manage._merge_lookup_metadata(
            {"source": "wiki", "image_url": "https://img/wiki.jpg", "tags": []},
            {"source": "imdb", "image_url": "https://img/imdb.jpg", "year": 2024, "duration_seconds": 7200, "tags": ["sci-fi"]},
        )
        self.assertEqual(merged["image_url"], "https://img/wiki.jpg")
        self.assertEqual(merged["year"], 2024)
        self.assertEqual(merged["duration_seconds"], 7200)
        self.assertEqual(merged["tags"], ["sci-fi"])

        # JSON-LD extraction
        ld = manage._extract_json_ld_metadata([
            json.dumps({
                "@type": "VideoObject",
                "name": "Demo Video",
                "description": "A short public clip.",
                "thumbnailUrl": ["https://cdn.example.com/thumb.jpg"],
                "duration": "PT4M30S",
                "uploadDate": "2025-02-10",
                "keywords": "coding, python",
                "author": {"@type": "Person", "name": "Jane"},
            })
        ])
        self.assertEqual(ld["title"], "Demo Video")
        self.assertEqual(ld["duration_seconds"], 270)
        self.assertEqual(ld["year"], 2025)
        self.assertEqual(ld["meta"], "Jane")
        self.assertEqual(ld["tags"], ["coding", "python"])

        # IMDb suggestion API
        fake_imdb = {"d": [{"id": "tt1375666", "l": "Inception", "q": "feature", "qid": "movie", "y": 2010, "s": "Leonardo DiCaprio", "i": {"imageUrl": "https://m.media-amazon.com/inception.jpg"}}]}
        with mock.patch.object(manage, "_http_json", return_value=fake_imdb):
            res = manage.lookup_imdb_suggestion("Inception", 2010, kind="movie")
        self.assertEqual(res["source"], "imdb")
        self.assertEqual(res["external_id"], "imdb:tt1375666")
        self.assertEqual(res["year"], 2010)

        # Kitsu anime API
        fake_kitsu = {"data": [{"id": "12", "attributes": {"canonicalTitle": "Cowboy Bebop", "slug": "cowboy-bebop", "subtype": "TV", "episodeCount": 26, "status": "finished", "startDate": "1998-04-03", "averageRating": "82.4", "synopsis": "Bounty hunters in space.", "posterImage": {"large": "https://media.kitsu.app/bebop.jpg"}}}]}
        with mock.patch.object(manage, "_http_json", return_value=fake_kitsu):
            kres = manage.lookup_kitsu_anime("Cowboy Bebop", 1998, anime_movie=False)
        self.assertEqual(kres["source"], "kitsu")
        self.assertEqual(kres["rating"], 8.2)
        self.assertEqual(kres["seasons"][0]["episodes"], 26)

        # Google Books API
        fake_gbooks = {"items": [{"id": "abc", "volumeInfo": {"title": "Dune", "authors": ["Frank Herbert"], "publishedDate": "1965", "pageCount": 688, "averageRating": 4.5, "categories": ["Science Fiction"], "description": "Desert planet epic.", "imageLinks": {"thumbnail": "http://books.google.com/cover.jpg&edge=curl"}, "infoLink": "https://books.google.com/dune"}}]}
        with mock.patch.object(manage, "_http_json", return_value=fake_gbooks):
            bres = manage.lookup_google_books("Dune", 1965, "Frank Herbert")
        self.assertEqual(bres["source"], "google-books")
        self.assertEqual(bres["total_pages"], 688)
        self.assertEqual(bres["rating"], 9.0)
        self.assertTrue(bres["image_url"].startswith("https://"))

        # GitHub, PyPI, npm, HN, Spotify oEmbed previews
        with mock.patch.object(manage, "_http_json", return_value={"full_name": "pallets/flask", "description": "WSGI web app framework", "language": "Python", "stargazers_count": 68000, "topics": ["web", "python"], "created_at": "2010-04-06T00:00:00Z", "owner": {"avatar_url": "https://avatars.githubusercontent.com/u/1"}}):
            gh = manage.fetch_page_preview("https://github.com/pallets/flask")
        self.assertEqual(gh["source"], "github")
        self.assertEqual(gh["title"], "pallets/flask")
        self.assertIn("python", gh["tags"])

        with mock.patch.object(manage, "_http_json", return_value={"info": {"name": "requests", "version": "2.32.0", "license": "Apache-2.0", "summary": "Python HTTP for Humans.", "keywords": "http,client"}}):
            py = manage.fetch_page_preview("https://pypi.org/project/requests/")
        self.assertEqual(py["source"], "pypi")
        self.assertEqual(py["title"], "requests")

        with mock.patch.object(manage, "_http_json", return_value={"name": "vite", "dist-tags": {"latest": "6.0.0"}, "license": "MIT", "description": "Next generation frontend tooling", "keywords": ["build", "dev-server"]}):
            np = manage.fetch_page_preview("https://www.npmjs.com/package/vite")
        self.assertEqual(np["source"], "npm")
        self.assertEqual(np["title"], "vite")

        with mock.patch.object(manage, "_http_json", return_value={"id": 12345, "title": "Show HN: Example", "by": "alice", "score": 250, "descendants": 42}):
            hn = manage.fetch_page_preview("https://news.ycombinator.com/item?id=12345")
        self.assertEqual(hn["source"], "hackernews")
        self.assertIn("250 pts", hn["meta"])

        with mock.patch.object(manage, "_http_json", return_value={"title": "Cool Track", "author_name": "Artist", "thumbnail_url": "https://i.scdn.co/image/abc", "provider_name": "Spotify"}):
            sp = manage.fetch_page_preview("https://open.spotify.com/track/xyz")
        self.assertEqual(sp["source"], "spotify")
        self.assertEqual(sp["image_url"], "https://i.scdn.co/image/abc")

        # Generic video HTML preview extracts duration, tags/categories, and likes from standard markup
        sample_video_html = (
            b'<html><head>'
            b'<meta property="og:title" content="Sample Clip">'
            b'<meta property="og:description" content="Sample description.">'
            b'<meta property="og:image" content="https://cdn.example.com/thumb.jpg">'
            b'<meta property="video:duration" content="373" />'
            b'<meta name="ctx" data-context-category="60FPS,Amateur,Compilation" data-context-tag="sample-tag,demo-clip" />'
            b'<script type="application/ld+json">{"@context":"https://schema.org/","@type":"VideoObject",'
            b'"name":"Sample Clip","duration":"PT00H06M13S","uploadDate":"2022-06-21T06:02:16+00:00",'
            b'"author":{"@type":"Person","name":"CreatorName"},'
            b'"interactionStatistic":[{"@type":"InteractionCounter","interactionType":"https://schema.org/WatchAction","userInteractionCount":6762353},'
            b'{"@type":"InteractionCounter","interactionType":"https://schema.org/LikeAction","userInteractionCount":11147}]}</script>'
            b'</head><body>'
            b'<script>var flashvars_1 = {"video_duration":373,"image_url":"https:\\/\\/cdn.example.com\\/alt.jpg"};</script>'
            b'<div id="js-shareData" data-duration="373"></div>'
            b'<script>window.dataLayer = []; window.dataLayer.push({"videodata":{"categories_in_video":"Tutorial,HD,Science"}});</script>'
            b'<div class="categoriesWrapper"><a data-label="category" href="/video?c=1">Documentary</a></div>'
            b'</body></html>'
        )
        with mock.patch.object(manage, "_http_fetch", return_value=(sample_video_html, "text/html", "https://video.example.org/watch?v=1")):
            vp = manage.fetch_page_preview("https://video.example.org/watch?v=1")
        self.assertEqual(vp["title"], "Sample Clip")
        self.assertEqual(vp["duration_seconds"], 373)
        self.assertEqual(vp["likes"], 11147)
        self.assertEqual(vp["year"], 2022)
        self.assertIn("60fps", vp["tags"])
        self.assertIn("sample-tag", vp["tags"])

        # Fallback duration from data-duration and inline videoDuration, plus categoriesWrapper tags
        inline_video_html = (
            b'<html><head><meta property="og:title" content="Inline Dur"></head>'
            b'<script>var config = {"captcha": false}; var CLIPS_DATA = {"videoDuration":732,"posterUrl":"https:\\/\\/cdn.example.org\\/poster.jpg"};</script>'
            b'<div class="categoriesWrapper"><a data-label="category" href="/video?c=2">Music</a><a data-label="tag">Suggest</a></div>'
            b'<div class="tagsWrapper"><a href="/video/search?search=live">Live</a></div></html>'
        )
        with mock.patch.object(manage, "_http_fetch", return_value=(inline_video_html, "text/html", "https://video.example.org/watch?v=2")):
            vp2 = manage.fetch_page_preview("https://video.example.org/watch?v=2")
        self.assertEqual(vp2["duration_seconds"], 732)
        self.assertEqual(vp2["image_url"], "https://cdn.example.org/poster.jpg")
        self.assertEqual(vp2["tags"], ["music", "live"])

        # Actual CAPTCHA / anti-bot challenge stops cleanly with an explicit error
        captcha_html = b"<html><title>Just a moment...</title><body>cf-browser-verification</body></html>"
        with mock.patch.object(manage, "_http_fetch", return_value=(captcha_html, "text/html", "https://video.example.org/watch?v=3")):
            with self.assertRaises(RuntimeError) as ctx:
                manage.fetch_page_preview("https://video.example.org/watch?v=3")
            self.assertIn("CAPTCHA", str(ctx.exception))

    def test_http_fetch_retries_five_times_and_reports_error(self):
        attempts = []

        def fake_open(req, timeout=None):
            attempts.append(req.full_url)
            raise manage.urllib.error.HTTPError(req.full_url, 503, "Service Unavailable", {}, None)

        fake_opener = mock.MagicMock()
        fake_opener.open.side_effect = fake_open
        with mock.patch.object(manage, "_assert_public_url"), \
             mock.patch.object(manage.urllib.request, "build_opener", return_value=fake_opener), \
             mock.patch.object(manage.time, "sleep"):
            with self.assertRaises(RuntimeError) as ctx:
                manage._http_fetch("https://example.com/slow")
        self.assertEqual(len(attempts), 5)
        self.assertIn("5 attempts", str(ctx.exception))
        self.assertIn("HTTP 503", str(ctx.exception))

    def test_refresh_preserves_existing_real_cover_on_failure(self):
        # Create a real PNG-like thumbnail on disk (>500 bytes)
        png_bytes = b"\x89PNG\r\n\x1a\n" + (b"\x00" * 600)
        rel, _aspect = manage.save_thumbnail_bytes("keep-cover-item", png_bytes, "image/png")
        existing = {
            "thumbnail": rel,
            "thumbnail_kind": "preview",
            "thumbnail_source": "og-preview",
            "aspect": "landscape",
        }
        warnings = []
        with mock.patch.object(manage, "fetch_page_preview", side_effect=RuntimeError("Failed to load example.com after 5 attempts (HTTP 503 Service Unavailable)")):
            out_rel, out_kind, out_source, out_aspect, _ = manage.resolve_thumbnail(
                item_id="keep-cover-item",
                title="Keep Cover Item",
                item_type="link",
                folder="Links",
                url="https://example.com/down",
                year=None,
                summary="",
                meta="",
                tags=[],
                thumbnail_arg=None,
                diagram_spec=None,
                flow=None,
                mal_id=None,
                no_fetch=False,
                screenshot=False,
                warnings=warnings,
                existing_thumbnail=existing,
            )
        self.assertEqual(out_rel, rel)
        self.assertEqual(out_kind, "preview")
        self.assertEqual(out_source, "og-preview")
        self.assertTrue(manage.resolve_storage_path(rel).exists())
        self.assertTrue(any("Kept existing cover image" in w for w in warnings))
        self.assertTrue(any("5 attempts" in w for w in warnings))

    def test_trash_restore_merge_and_thumbnails_with_undo(self):
        _, m1 = self.run_cli([
            "add", "--type", "movie", "--title", "Dune", "--year", "2021", "--folder", "Movies", "--no-fetch",
        ])
        _, m2 = self.run_cli([
            "add", "--type", "movie", "--title", "Secret Film", "--year", "2022", "--folder", "Movies", "--nsfw", "--no-fetch",
        ])
        self.assertTrue(m1["thumbnail"].startswith("assets/thumbnails/") and ".trash" not in m1["thumbnail"])
        self.assertTrue(m2["thumbnail"].startswith("assets/thumbnails/.private/"))

        # Trash the whole Movies folder -> retains folder path, sets trashed_at, moves thumbs to .trash/
        res = manage.trash_items_by_ids([], folders=["Movies"])
        self.assertTrue(res["ok"])
        self.assertEqual(len(res["trashed"]), 2)
        items = manage.load_catalog()["items"]
        for it in items:
            self.assertTrue(manage.is_trashed(it))
            self.assertEqual(it["folder"], "Movies")
            self.assertTrue(it["thumbnail"].startswith("assets/thumbnails/.trash/"), it["thumbnail"])
            self.assertTrue(manage.resolve_storage_path(it["thumbnail"]).exists())

        # Verify passes with trashed items whose thumbnails live in .trash/
        _, vres = self.run_cli(["verify"])
        self.assertTrue(vres["ok"], vres)
        self.assertFalse(any(".trash/" in w for w in vres["warnings"]), vres["warnings"])

        # Add a brand new movie into a recreated Movies folder (and even re-add same title "Dune")
        _, m3 = self.run_cli([
            "add", "--type", "movie", "--title", "Dune", "--year", "2021", "--folder", "Movies", "--no-fetch",
        ])
        self.assertNotEqual(m3["id"], m1["id"])
        self.assertFalse(manage.is_trashed(manage.load_catalog()["items"][0] if manage.load_catalog()["items"][0]["id"] == m3["id"] else [x for x in manage.load_catalog()["items"] if x["id"] == m3["id"]][0]))

        # Restore the deleted Movies folder -> merges into Movies, private thumb returns to .private/
        rres = manage.restore_items_by_ids([], folders=["Movies"])
        self.assertTrue(rres["ok"])
        self.assertEqual(len(rres["restored"]), 2)
        by_id = {it["id"]: it for it in manage.load_catalog()["items"]}
        self.assertFalse(manage.is_trashed(by_id[m1["id"]]))
        self.assertFalse(manage.is_trashed(by_id[m2["id"]]))
        self.assertEqual(by_id[m1["id"]]["folder"], "Movies")
        self.assertEqual(by_id[m2["id"]]["folder"], "Movies")
        self.assertTrue(by_id[m1["id"]]["thumbnail"].startswith("assets/thumbnails/") and ".trash" not in by_id[m1["id"]]["thumbnail"])
        self.assertTrue(by_id[m2["id"]]["thumbnail"].startswith("assets/thumbnails/.private/"))
        self.assertTrue(manage.resolve_storage_path(by_id[m1["id"]]["thumbnail"]).exists())
        self.assertTrue(manage.resolve_storage_path(by_id[m2["id"]]["thumbnail"]).exists())

        # Undo restore -> moves both back to Trash & .trash/
        ures = manage.undo_last_action()
        self.assertTrue(ures["ok"])
        by_id_u = {it["id"]: it for it in manage.load_catalog()["items"]}
        self.assertTrue(manage.is_trashed(by_id_u[m1["id"]]))
        self.assertTrue(by_id_u[m1["id"]]["thumbnail"].startswith("assets/thumbnails/.trash/"))
        self.assertTrue(by_id_u[m2["id"]]["thumbnail"].startswith("assets/thumbnails/.trash/"))

        # Redo restore -> back out of Trash & .private/ restored
        redores = manage.redo_last_action()
        self.assertTrue(redores["ok"])
        by_id_r = {it["id"]: it for it in manage.load_catalog()["items"]}
        self.assertFalse(manage.is_trashed(by_id_r[m1["id"]]))
        self.assertTrue(by_id_r[m2["id"]]["thumbnail"].startswith("assets/thumbnails/.private/"))

        # Dropping trashed Movies folder onto Movies merges (never creates Movies/Movies)
        manage.trash_items_by_ids([m1["id"]])
        r_merge = manage.restore_items_by_ids([], folders=["Movies"], to_folder="Movies")
        self.assertTrue(r_merge["ok"])
        by_id_m = {it["id"]: it for it in manage.load_catalog()["items"]}
        self.assertEqual(by_id_m[m1["id"]]["folder"], "Movies")

    def test_trash_cleanup_empty_and_auto_purge_30_days(self):
        _, a = self.run_cli(["add", "--type", "movie", "--title", "Fresh", "--folder", "Movies", "--no-fetch"])
        _, b = self.run_cli(["add", "--type", "movie", "--title", "SixDaysOld", "--folder", "Movies", "--no-fetch"])
        _, c = self.run_cli(["add", "--type", "movie", "--title", "ThirtyOneDaysOld", "--folder", "Movies", "--no-fetch"])
        _, d = self.run_cli(["add", "--type", "movie", "--title", "SelectedOne", "--folder", "Movies", "--no-fetch"])

        manage.trash_items_by_ids([a["id"], b["id"], c["id"], d["id"]])
        now_dt = datetime.now().astimezone()
        items = manage.load_catalog()["items"]
        for it in items:
            if it["id"] == a["id"]:
                it["trashed_at"] = (now_dt - timedelta(days=1)).isoformat(timespec="seconds")
            elif it["id"] == b["id"]:
                it["trashed_at"] = (now_dt - timedelta(days=6)).isoformat(timespec="seconds")
            elif it["id"] == c["id"]:
                it["trashed_at"] = (now_dt - timedelta(days=31)).isoformat(timespec="seconds")
            elif it["id"] == d["id"]:
                it["trashed_at"] = (now_dt - timedelta(days=2)).isoformat(timespec="seconds")
        manage.save_catalog(items)

        # Auto-purge deletes only >= 30 days old without creating an undo snapshot
        undo_before = manage.get_undo_info()["count"]
        pres = manage.purge_expired_trash(days=30)
        self.assertEqual([x["id"] for x in pres["removed"]], [c["id"]])
        self.assertEqual(manage.get_undo_info()["count"], undo_before)

        # Cleanup with selected items deletes only those selected
        cres_sel = manage.cleanup_trash(item_ids=[d["id"]])
        self.assertEqual([x["id"] for x in cres_sel["removed"]], [d["id"]])
        # Undo restores d back into .trash/
        manage.undo_last_action()
        by_id = {it["id"]: it for it in manage.load_catalog()["items"]}
        self.assertIn(d["id"], by_id)
        self.assertTrue(manage.resolve_storage_path(by_id[d["id"]]["thumbnail"]).exists())

        # Cleanup without selection deletes items > 5 days old (b)
        cres = manage.cleanup_trash(days=5)
        self.assertEqual([x["id"] for x in cres["removed"]], [b["id"]])

        # Empty trash deletes remaining (a, d) and Undo restores both!
        eres = manage.empty_trash()
        self.assertEqual(len(eres["removed"]), 2)
        self.assertEqual(len(manage.load_catalog()["items"]), 0)
        manage.undo_last_action()
        self.assertEqual(len(manage.load_catalog()["items"]), 2)
        for it in manage.load_catalog()["items"]:
            self.assertTrue(manage.is_trashed(it))
            self.assertTrue(manage.resolve_storage_path(it["thumbnail"]).exists())

    def test_server_allows_trash_thumbnail_paths(self):
        handler = object.__new__(server_mod.CatalogRequestHandler)
        self.assertTrue(handler._is_allowed_relpath("/assets/thumbnails/.trash/sample.jpg"))
        self.assertFalse(handler._is_allowed_relpath("/assets/thumbnails/.trash/../secret.txt"))
        self.assertFalse(handler._is_allowed_relpath("/.trash/sample.jpg"))

    def test_place_type_folders_links_and_status_rules(self):
        self.assertEqual(manage.normalize_type("place"), "place")
        self.assertEqual(manage.normalize_type("restaurant"), "place")
        self.assertEqual(manage.normalize_type(None, "Places/Cafes"), "place")
        self.assertEqual(manage.normalize_folder("places/bengaluru", "place")[0], "Places/Bengaluru")
        self.assertEqual(manage.normalize_folder(None, "place")[0], "Places")

        # Status verbs
        self.assertEqual(manage.status_label_for_type("wishlisted", "place"), "To Visit")
        self.assertEqual(manage.status_label_for_type("in-progress", "place"), "Visiting")
        self.assertEqual(manage.status_label_for_type("complete", "place"), "Visited")
        self.assertEqual(manage.status_label_for_type("bookmarked", "place"), "Bookmarked")
        self.assertEqual(manage.status_label_for_type("booked", "place"), "Booked")
        self.assertEqual(manage.status_label_for_type("rented", "place"), "Booked")

        # Aliases & normalization rules for places
        self.assertEqual(manage.normalize_status("to visit", "Places", "place"), "wishlisted")
        self.assertEqual(manage.normalize_status("visiting", "Places", "place"), "in-progress")
        self.assertEqual(manage.normalize_status("visited", "Places", "place"), "complete")
        self.assertEqual(manage.normalize_status("booked", "Places", "place"), "booked")
        self.assertEqual(manage.normalize_status("rented", "Places", "place"), "booked")
        with self.assertRaises(manage.CatalogError):
            manage.normalize_status("bought", "Places", "place")

        # Sync history converts rented -> booked for places
        item = {"type": "place", "status": "rented", "status_history": [{"status": "rented", "at": "2026-12-01T12:00:00+05:30"}]}
        manage.sync_status_history(item)
        self.assertEqual(item["status"], "booked")
        self.assertEqual(item["status_history"][-1]["status"], "booked")

        # URL type inference & link labels
        g_url = "https://www.google.co.in/maps/place/Third+Wave+Coffee/@12.9716,77.5946,17z/data=!3d12.9751!4d77.6050"
        a_url = "https://maps.apple.com/place?auid=123456&ll=12.9751,77.6050&name=Third+Wave+Coffee"
        self.assertEqual(manage._infer_type_from_url(g_url), "place")
        self.assertEqual(manage._infer_type_from_url("https://maps.app.goo.gl/abc123"), "place")
        self.assertEqual(manage._infer_type_from_url(a_url), "place")
        self.assertEqual(manage._infer_type_from_url("https://maps.apple/p/XYZ"), "place")
        self.assertEqual(manage.derive_link_label(g_url), "google maps")
        self.assertEqual(manage.derive_link_label("https://maps.app.goo.gl/abc123"), "google maps")
        self.assertEqual(manage.derive_link_label(a_url), "apple maps")

    def test_parse_maps_urls_prefers_exact_pin(self):
        # Google Maps URL where @lat,lon camera center differs from !3d!4d pin
        g_url = (
            "https://www.google.com/maps/place/Blue+Tokai+Coffee/@12.9700,77.6000,17z/"
            "data=!3m1!4b1!4m6!3m5!1s0x3bae1670c9b44e6d:0xf8dfc3e8517e4fe0!8m2!3d12.9752!4d77.6048!16s"
        )
        gp = manage.parse_maps_url(g_url)
        self.assertIsNotNone(gp)
        assert gp is not None
        self.assertEqual(gp["provider"], "google-maps")
        self.assertEqual(gp["place_name"], "Blue Tokai Coffee")
        self.assertAlmostEqual(gp["lat"], 12.9752, places=4)
        self.assertAlmostEqual(gp["lon"], 77.6048, places=4)
        self.assertEqual(gp["zoom"], 17.0)
        self.assertEqual(gp["external_id"], "gmaps:ftid:0x3bae1670c9b44e6d:0xf8dfc3e8517e4fe0")

        # Short Google Maps link
        gs = manage.parse_maps_url("https://maps.app.goo.gl/TestShort")
        self.assertTrue(gs["is_short"])
        self.assertEqual(gs["provider"], "google-maps")

        # Apple Maps URL
        a_url = "https://maps.apple.com/?ll=12.9719,77.6412&q=MTR+Cafe&address=14+Lalbagh+Rd&auid=98765&z=16"
        ap = manage.parse_maps_url(a_url)
        self.assertIsNotNone(ap)
        assert ap is not None
        self.assertEqual(ap["provider"], "apple-maps")
        self.assertEqual(ap["place_name"], "MTR Cafe")
        self.assertAlmostEqual(ap["lat"], 12.9719, places=4)
        self.assertAlmostEqual(ap["lon"], 77.6412, places=4)
        self.assertEqual(ap["address"], "14 Lalbagh Rd")
        self.assertEqual(ap["zoom"], 16.0)
        self.assertEqual(ap["external_id"], "amaps:auid:98765")

    def test_place_html_summary_email_and_pin_preview_fallback(self):
        html_doc = """
        <html><head>
        <meta property="og:title" content="Test Roasters - Google Maps">
        <meta property="og:description" content="★★★★★ · Coffee shop · Indiranagar">
        <meta property="og:image" content="https://maps.google.com/maps/api/staticmap?center=12.9752,77.6048&amp;zoom=17&amp;size=900x900">
        <script type="application/ld+json">{
          "@context": "https://schema.org",
          "@type": "CafeOrCoffeeShop",
          "name": "Test Roasters",
          "description": "Specialty pour-over coffee and sourdough baked fresh every morning.",
          "telephone": "+91 80 4123 4567",
          "email": "hello@testroasters.in",
          "url": "https://testroasters.in",
          "address": {"streetAddress": "12 Church St", "addressLocality": "Bengaluru"},
          "aggregateRating": {"ratingValue": 4.6, "bestRating": 5},
          "openingHours": "Mo-Su 08:00-22:00"
        }</script>
        </head><body></body></html>
        """
        meta = manage._extract_place_details_from_html(html_doc, "https://www.google.com/maps/place/Test+Roasters/@12.9752,77.6048,17z", "google-maps")
        self.assertEqual(meta["title"], "Test Roasters")
        self.assertEqual(meta["rating"], 9.2)
        self.assertEqual(meta["telephone"], "+91 80 4123 4567")
        self.assertEqual(meta["email"], "hello@testroasters.in")
        self.assertEqual(meta["website"], "https://testroasters.in")
        self.assertEqual(meta["opening_hours"], "Mo-Su 08:00-22:00")
        self.assertTrue(meta["staticmap_centered"])

        summary = manage._format_place_summary(
            about=meta["summary"],
            address=meta["address"],
            hours=meta["opening_hours"],
            phone=meta["telephone"],
            website=meta["website"],
            email=meta["email"],
        )
        self.assertIn("Specialty pour-over coffee", summary)
        self.assertIn("\n\nAddress: 12 Church St, Bengaluru", summary)
        self.assertIn("\nHours: Mo-Su 08:00-22:00", summary)
        self.assertIn("\nPhone: +91 80 4123 4567", summary)
        self.assertIn("\nWebsite: https://testroasters.in", summary)
        self.assertIn("\nEmail: hello@testroasters.in", summary)

        # Email extraction skips junk assets/domains
        self.assertEqual(manage._extract_email_from_text("hero@2x.png noreply@foo.in a@example.com mailto:hi@cafe.co.in"), "hi@cafe.co.in")

        # Centered staticmap pin SVG fallback draws a pin marker
        pinned_svg = manage._wrap_staticmap_with_pin_svg(b"\x89PNG\r\n\x1a\n" + b"0" * 600, "image/png", title="Test Roasters")
        svg_text = pinned_svg.decode("utf-8")
        self.assertIn("<image href=\"data:image/png;base64,", svg_text)
        self.assertIn("Test Roasters", svg_text)
        self.assertIn("#e11d48", svg_text)

        # cmd_add preserves multiline summary & uses pinpointed preview fallback when MapKit is mocked off
        fake_preview = {
            "source": "google-maps",
            "title": "Test Roasters",
            "meta": "Coffee shop",
            "rating": 9.2,
            "summary": summary,
            "preserve_summary": True,
            "tags": ["coffee-shop"],
            "lat": 12.9752,
            "lon": 77.6048,
            "zoom": 17.0,
        }
        with mock.patch.object(manage, "fetch_maps_preview", return_value=fake_preview), \
             mock.patch.object(manage, "try_mapkit_snapshot", return_value=None):
            code, res = manage.run_cli_capture([
                "add",
                "--url", "https://www.google.com/maps/place/Test+Roasters/@12.9752,77.6048,17z",
                "--status", "rented",
            ])
        self.assertEqual(code, 0, res)
        item = manage.load_catalog()["items"][0]
        self.assertEqual(item["type"], "place")
        self.assertEqual(item["folder"], "Places")
        self.assertEqual(item["status"], "booked")  # rented -> booked for places
        self.assertEqual(item["meta"], "Coffee shop")
        self.assertEqual(item["rating"], 9.2)
        self.assertIn("\nPhone: +91 80 4123 4567", item["summary"])
        self.assertIn("\nEmail: hello@testroasters.in", item["summary"])
        self.assertTrue(manage.resolve_storage_path(item["thumbnail"]).exists())


if __name__ == "__main__":
    unittest.main()
