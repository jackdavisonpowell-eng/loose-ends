#!/usr/bin/env python3
"""Tests for loose-ends.

The store is a file the tool rewrites completely on every command, and a human
edits by hand in between. So the tests care about two things above all:
nothing a human typed is ever lost, and two writers never clobber each other.

    python3 -m unittest -v test_loose_ends
"""
import datetime as dt
import importlib.machinery
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "loose-ends"


def _load_module():
    loader = importlib.machinery.SourceFileLoader("looseends", str(SCRIPT))
    spec = importlib.util.spec_from_loader("looseends", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


le = _load_module()
TODAY = dt.date.today().isoformat()


def days_ago(n):
    return (dt.date.today() - dt.timedelta(days=n)).isoformat()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.file = self.dir / "list.md"
        self.addCleanup(self.tmp.cleanup)

    def env(self):
        e = dict(os.environ)
        e.update(LOOSE_ENDS_FILE=str(self.file),
                 XDG_CONFIG_HOME=str(self.dir / "cfg"),   # never read the dev's real config
                 XDG_CACHE_HOME=str(self.dir / "cache"),
                 NO_COLOR="1")
        return e

    def run_cli(self, *args, check=True, stdin=None, strict=False):
        # Most tests aren't about the who / done-when / proof gate: fill it in
        # for them. strict=True runs the command exactly as written.
        args = list(args)
        if not strict and args[:1] == ["add"]:
            args += [] if "--who" in args else ["--who", "agent"]
            args += [] if "--done-when" in args else ["--done-when", "the test says so"]
        if not strict and args[:1] == ["done"] and "--proof" not in args:
            args += ["--proof", "test"]
        p = subprocess.run([sys.executable, str(SCRIPT), *args], env=self.env(),
                           capture_output=True, text=True, input=stdin)
        if check and p.returncode != 0:
            self.fail(f"loose-ends {' '.join(args)} failed: {p.stderr}")
        return p

    def add(self, *args):
        """-> the id of the item just added or bumped."""
        return self.run_cli("add", *args).stdout.split()[1].rstrip(":")

    def body(self):
        return self.file.read_text(encoding="utf-8")

    def items(self):
        return json.loads(self.run_cli("json", "--all").stdout)["items"]

    def by_text(self, text):
        return next(i for i in self.items() if i["text"] == text)


class TestBasics(Base):
    def test_add_list_done_roundtrip(self):
        ident = self.add("ship the thing", "-p", "high", "-t", "work")
        self.assertIn("ship the thing", self.run_cli().stdout)
        self.run_cli("done", ident)
        self.assertNotIn("ship the thing", self.run_cli().stdout)
        self.assertIn("ship the thing", self.run_cli("list", "--done").stdout)
        it = self.by_text("ship the thing")
        self.assertEqual((it["status"], it["priority"], it["tags"], it["done_at"]),
                         ("done", "high", ["work"], TODAY))

    def test_id_prefix_and_ambiguity(self):
        ident = self.add("prefix target")
        self.run_cli("done", ident[:4])
        self.assertEqual(self.by_text("prefix target")["status"], "done")
        p = self.run_cli("done", "zzzzzzzz", check=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("no loose end", p.stderr)

    def test_duplicate_add_bumps_and_merges(self):
        self.run_cli("add", "buy milk", "-t", "errands")
        self.run_cli("add", "  BUY   MILK ", "-t", "shop", "-d", "oat", "-p", "urgent")
        items = [i for i in self.items() if i["status"] == "open"]
        self.assertEqual(len(items), 1)
        it = items[0]
        self.assertEqual(it["count"], 2)
        self.assertEqual(it["priority"], "urgent", "a re-file at higher priority should promote")
        self.assertEqual(it["tags"], ["errands", "shop"])
        self.assertIn("oat", it["details"])
        self.assertIn("×2", self.body())

    def test_priority_sort_order(self):
        for tier in ("someday", "urgent", "normal", "low", "high"):
            self.run_cli("add", f"item {tier}", "-p", tier)
        got = [i["priority"] for i in self.items() if i["status"] == "open"]
        self.assertEqual(got, le.TIERS)

    def test_details_and_stdin(self):
        ident = self.run_cli("add", "with notes", "-d", "-", stdin="line one\nline two\n").stdout.split()[1].rstrip(":")
        self.assertEqual(self.by_text("with notes")["details"], "line one\nline two\ndone when: the test says so")
        self.run_cli("set", ident, "-d", "line three", "--append")
        self.assertIn("line three", self.by_text("with notes")["details"])
        self.assertIn("    ↳ line one", self.body())

    def test_reopen_and_rm(self):
        ident = self.add("temporary")
        self.run_cli("done", ident)
        self.run_cli("reopen", ident)
        self.assertEqual(self.by_text("temporary")["status"], "open")
        self.run_cli("rm", ident)
        self.assertEqual(self.items(), [])

    def test_rm_survives_reconcile(self):
        """rm must not be undone by the merge-with-disk on write."""
        ident = self.add("delete me")
        self.run_cli("rm", ident)
        self.run_cli("add", "something else")
        self.assertNotIn("delete me", self.body())

    def test_missing_and_empty_file(self):
        self.assertIn("0 open", self.run_cli().stdout)
        self.assertIn("nothing open", self.run_cli("next").stdout)
        self.file.write_text("", encoding="utf-8")
        self.assertIn("0 open", self.run_cli().stdout)

    def test_path_and_version(self):
        self.assertEqual(self.run_cli("path").stdout.strip(), str(self.file))
        self.assertIn(le.__version__, self.run_cli("--version").stdout)


class TestHumanEdits(Base):
    """The file is edited by hand between commands. Nothing may be lost."""

    def test_adopts_bare_handwritten_line(self):
        self.file.write_text("# Loose ends\n\n## Open (1)\n\n- [ ] fix the sink\n",
                             encoding="utf-8")
        self.assertIn("fix the sink", self.run_cli().stdout)
        self.run_cli("add", "unrelated")
        it = self.by_text("fix the sink")
        self.assertEqual(it["source"], "user")
        self.assertIn(f"`{it['id']}`", self.body())

    def test_handwritten_id_is_stable_before_it_is_written(self):
        self.file.write_text("# L\n\n## Open (1)\n\n- [ ] stable id please\n", encoding="utf-8")
        first = self.by_text("stable id please")["id"]
        self.assertEqual(self.by_text("stable id please")["id"], first)
        self.run_cli("done", first)          # addressable before it was ever persisted
        self.assertEqual(self.by_text("stable id please")["status"], "done")

    def test_foreign_section_is_preserved(self):
        self.file.write_text(
            "# L\n\n## Open (0)\n\n_nothing open_\n\n## Done (0)\n\n_nothing yet_\n"
            "\n## Notes\n\nsomething I typed that is not a task\n- a bullet\n",
            encoding="utf-8")
        self.run_cli("add", "new item")
        body = self.body()
        self.assertIn("something I typed that is not a task", body)
        self.assertIn("- a bullet", body)
        self.assertIn("## Notes", body)

    def test_stray_prose_is_not_eaten_into_an_item(self):
        self.file.write_text(
            "# L\n\n## Open (1)\n\n- [ ] `aaaaaaaa` real task — _user, 2026-01-01_\n"
            "a stray unindented line\n", encoding="utf-8")
        self.run_cli("add", "other")
        self.assertIn("a stray unindented line", self.body())
        self.assertNotIn("stray", self.by_text("real task")["details"])

    def test_indented_continuation_becomes_details(self):
        self.file.write_text(
            "# L\n\n## Open (1)\n\n- [ ] `bbbbbbbb` task — _user, 2026-01-01_\n"
            "    ↳ with an arrow\n    and without one\n", encoding="utf-8")
        d = self.by_text("task")["details"]
        self.assertIn("with an arrow", d)
        self.assertIn("and without one", d)

    def test_checked_box_by_hand_counts_as_done(self):
        self.file.write_text("# L\n\n## Open (1)\n\n- [x] `cccccccc` I did this — _user, 2026-01-01_\n",
                             encoding="utf-8")
        self.assertEqual(self.by_text("I did this")["status"], "done")

    def test_explicit_normal_tier_parses(self):
        self.file.write_text(
            "# L\n\n## Open (1)\n\n- [ ] `dddddddd` **[normal]** plain — _user, 2026-01-01_\n",
            encoding="utf-8")
        it = self.by_text("plain")
        self.assertEqual(it["priority"], "normal")
        self.assertNotIn("[normal]", it["text"])

    def test_write_is_idempotent(self):
        self.run_cli("add", "one", "-p", "high", "-t", "a", "-d", "note")
        self.run_cli("add", "two")
        self.run_cli("add", "three", "-p", "someday")
        first = self.body()
        self.run_cli("list")
        self.run_cli("add", "three", "-p", "someday")   # a bump changes ×N, so re-read instead
        second = self.body()
        self.assertIn("×2", second)
        # a pure read must never rewrite the file
        before = self.body()
        self.run_cli()
        self.run_cli("stats")
        self.run_cli("json")
        self.assertEqual(self.body(), before)
        self.assertTrue(first.startswith("---") or first.startswith("#"))

    def test_a_write_never_edits_an_item_it_was_not_asked_to_touch(self):
        """Every command rewrites the whole file. Bystander items must come out
        byte-identical — including notes that repeat a line on purpose."""
        untouched = ("- [ ] `eeeeeeee` **[high]** bystander — _user, 2026-01-01_ #keep ×3\n"
                     "    ↳ status: waiting\n"
                     "    ↳ retried, no change\n"
                     "    ↳ status: waiting\n")
        self.file.write_text(f"# L\n\n## Open (1)\n\n{untouched}", encoding="utf-8")
        for cmd in (("add", "unrelated one"), ("add", "unrelated two", "-p", "urgent"),
                    ("prio", "eeeeeeee", "high"), ("done", "unrelated"), ("merge",)):
            self.run_cli(*cmd, check=False)
            self.assertIn(untouched, self.body(),
                          f"`{' '.join(cmd)}` rewrote a bystander item")

    def test_unicode_and_markdown_in_text_survives(self):
        text = "café — ship `code` with #hash and — dashes"
        self.run_cli("add", text)
        self.assertEqual(self.by_text(text)["text"], text)


class TestConcurrency(Base):
    def test_parallel_writers_do_not_lose_items(self):
        """Eight processes adding at once on one machine: the flock has to hold."""
        with ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(lambda n: self.run_cli("add", f"parallel {n}"), range(8)))
        texts = {i["text"] for i in self.items()}
        for n in range(8):
            self.assertIn(f"parallel {n}", texts)

    def test_write_reconciles_with_a_change_made_underneath_it(self):
        """A sync daemon replaces the file while a command is mid-flight. The
        lock cannot help — the other writer was on another machine."""
        self.run_cli("add", "mine")
        with le.Store(str(self.file)) as s:
            s.items[0]["priority"] = "urgent"
            s.authoritative.add(s.items[0]["id"])
            # ... meanwhile, the sync daemon lands another machine's version:
            other, pre, extra = le.read(str(self.file))
            other.append({"id": "99999999", "text": "theirs", "details": "", "source": "other",
                          "status": "open", "priority": "high", "tags": [], "count": 1,
                          "created_at": TODAY, "done_at": ""})
            le.write(str(self.file), other, pre, extra)
        texts = {i["text"] for i in self.items()}
        self.assertEqual(texts, {"mine", "theirs"}, "neither writer may be dropped")
        self.assertEqual(self.by_text("mine")["priority"], "urgent",
                         "the touched item keeps the edit this command made")


class TestConflictAdoption(Base):
    def _conflict(self, name="list.sync-conflict-20260101-120000-ABCDEFG.md"):
        return self.dir / name

    def test_syncthing_conflict_is_merged_not_lost(self):
        self.run_cli("add", "on machine A")
        self.run_cli("add", "shared item")
        shared = self.by_text("shared item")["id"]
        conflict = self._conflict()
        conflict.write_text(
            "# L\n\n## Open (2)\n\n"
            "- [ ] `12341234` on machine B — _claude, 2026-01-01_ #b\n"
            f"- [ ] `{shared}` shared item — _claude, 2026-01-01_\n"
            "    ↳ B added this note\n", encoding="utf-8")
        out = self.run_cli("merge")
        self.assertIn("merged", out.stdout + out.stderr)
        texts = {i["text"] for i in self.items()}
        self.assertIn("on machine A", texts)
        self.assertIn("on machine B", texts)
        self.assertIn("B added this note", self.by_text("shared item")["details"])
        self.assertFalse(conflict.exists(), "the conflict copy is renamed aside once merged")
        self.assertTrue(Path(str(conflict) + ".merged").exists(), "and never deleted")

    def test_done_on_one_machine_wins_over_open_on_the_other(self):
        self.run_cli("add", "close me")
        ident = self.by_text("close me")["id"]
        self._conflict().write_text(
            f"# L\n\n## Done (1)\n\n- [x] `{ident}` close me — _claude, 2026-01-01 → done 2026-01-02_\n",
            encoding="utf-8")
        self.run_cli("merge")
        self.assertEqual(self.by_text("close me")["status"], "done")

    def test_any_write_command_adopts_conflicts(self):
        self._conflict().write_text(
            "# L\n\n## Open (1)\n\n- [ ] `55555555` from the conflict — _c, 2026-01-01_\n",
            encoding="utf-8")
        self.run_cli("add", "trigger")
        self.assertIn("from the conflict", {i["text"] for i in self.items()})

    def test_read_only_command_warns_about_pending_conflicts(self):
        self._conflict().write_text("# L\n\n## Open (0)\n\n_nothing open_\n", encoding="utf-8")
        self.assertIn("sync-conflict", self.run_cli().stderr)

    def test_dropbox_style_conflict_name(self):
        (self.dir / "list (conflicted copy 2026-01-01).md").write_text(
            "# L\n\n## Open (1)\n\n- [ ] `66666666` dropbox item — _c, 2026-01-01_\n",
            encoding="utf-8")
        self.run_cli("merge")
        self.assertIn("dropbox item", {i["text"] for i in self.items()})

    def test_merge_is_order_independent(self):
        a = {"id": "x", "text": "short", "details": "a", "source": "one", "status": "open",
             "priority": "low", "tags": ["p"], "count": 2, "created_at": "2026-01-02", "done_at": ""}
        b = {"id": "x", "text": "a longer version", "details": "b", "source": "two", "status": "done",
             "priority": "high", "tags": ["q"], "count": 1, "created_at": "2026-01-01",
             "done_at": "2026-01-05"}
        ab, ba = le.merge_item(a, b), le.merge_item(b, a)
        for k in ("status", "priority", "count", "text", "created_at", "done_at"):
            self.assertEqual(ab[k], ba[k], f"{k} must not depend on merge order")
        self.assertEqual(sorted(ab["tags"]), sorted(ba["tags"]))
        self.assertEqual(set(ab["details"].split("\n")), set(ba["details"].split("\n")))
        self.assertEqual(ab["status"], "done")
        self.assertEqual(ab["priority"], "high")
        self.assertEqual(ab["count"], 2)
        self.assertEqual(ab["created_at"], "2026-01-01")

    def test_no_conflicts_is_a_quiet_noop(self):
        self.run_cli("add", "x")
        before = self.body()
        self.assertIn("no sync-conflict", self.run_cli("merge").stdout)
        self.assertEqual(self.body(), before)


class TestTriage(Base):
    def seed(self, n=30):
        for i in range(n):
            self.run_cli("add", f"item {i:02d}", "-p", "normal" if i % 2 else "low")

    def test_default_listing_is_capped_but_says_so(self):
        self.seed()
        out = self.run_cli().stdout
        self.assertIn(f"showing {le.DEFAULT_LIMIT} of 30", out)
        self.assertIn("not shown", out)
        self.assertIn("loose-ends -a", out)

    def test_all_and_limit_flags(self):
        self.seed()
        self.assertIn("30 open item(s)", self.run_cli("-a").stdout)
        self.assertIn("showing 5 of 30", self.run_cli("-n", "5").stdout)

    def test_filters_are_never_capped(self):
        self.seed()
        out = self.run_cli("list", "-q", "item").stdout
        self.assertIn("30 open item(s)", out)

    def test_next_shows_one_item_with_its_notes(self):
        self.run_cli("add", "low thing", "-p", "low")
        self.run_cli("add", "the urgent one", "-p", "urgent", "-d", "pick up at step 3")
        out = self.run_cli("next").stdout
        self.assertIn("the urgent one", out)
        self.assertIn("pick up at step 3", out)
        self.assertNotIn("low thing", out)
        self.assertIn("loose-ends done", out)

    def test_stale_selects_old_items_oldest_first(self):
        self.file.write_text(
            "# L\n\n## Open (3)\n\n"
            f"- [ ] `aaaaaaa1` new one — _c, {TODAY}_\n"
            f"- [ ] `aaaaaaa2` old one — _c, {days_ago(20)}_\n"
            f"- [ ] `aaaaaaa3` ancient one — _c, {days_ago(90)}_\n", encoding="utf-8")
        out = self.run_cli("--stale").stdout
        self.assertNotIn("new one", out)
        self.assertLess(out.index("ancient one"), out.index("old one"))
        self.assertNotIn("ancient one", self.run_cli("--stale", "365").stdout)

    def test_query_searches_details_too(self):
        self.run_cli("add", "opaque title", "-d", "the needle is in here")
        self.assertIn("opaque title", self.run_cli("list", "-q", "needle").stdout)

    def test_stats_reports_the_shape_of_the_list(self):
        self.run_cli("add", "a", "-p", "urgent", "-t", "infra")
        self.run_cli("add", "b")
        self.run_cli("add", "b")
        ident = self.by_text("a")["id"]
        out = self.run_cli("stats").stdout
        self.assertIn("2 open", out)
        self.assertIn("urgent", out)
        self.assertIn("#infra", out)
        self.assertIn("filed more than once", out)
        self.run_cli("done", ident)
        self.assertIn("closed in 7d  1", self.run_cli("stats").stdout)

    def test_json_is_machine_readable(self):
        self.run_cli("add", "json me", "-t", "x")
        doc = json.loads(self.run_cli("json").stdout)
        self.assertEqual(doc["count"], 1)
        self.assertEqual(doc["file"], str(self.file))
        self.assertEqual(doc["items"][0]["tags"], ["x"])
        self.assertIn("age_days", doc["items"][0])


class TestArchive(Base):
    def seed_done(self):
        self.file.write_text(
            "# L\n\n## Open (1)\n\n"
            f"- [ ] `bbbbbbb1` still open — _c, {days_ago(90)}_\n"
            f"\n## Done (2)\n\n"
            f"- [x] `bbbbbbb2` old done — _c, {days_ago(90)} → done {days_ago(60)}_\n"
            f"    ↳ a note worth keeping\n"
            f"- [x] `bbbbbbb3` recent done — _c, {days_ago(3)} → done {days_ago(1)}_\n",
            encoding="utf-8")

    def archive_file(self):
        return self.dir / "list Archive.md"

    def test_archive_moves_only_old_done_items(self):
        self.seed_done()
        out = self.run_cli("archive", "--days", "30").stdout
        self.assertIn("archived 1", out)
        body, arch = self.body(), self.archive_file().read_text(encoding="utf-8")
        self.assertNotIn("old done", body)
        self.assertIn("recent done", body)
        self.assertIn("still open", body)
        self.assertIn("old done", arch)
        self.assertIn("a note worth keeping", arch, "details must survive the move")

    def test_archive_never_touches_open_items(self):
        self.seed_done()
        self.run_cli("archive", "--days", "0")
        self.assertIn("still open", self.body())
        self.assertNotIn("still open", self.archive_file().read_text(encoding="utf-8"))

    def test_archive_is_repeatable_and_accumulates(self):
        self.seed_done()
        self.run_cli("archive", "--days", "30")
        self.run_cli("archive", "--days", "0")
        arch = self.archive_file().read_text(encoding="utf-8")
        self.assertIn("old done", arch)
        self.assertIn("recent done", arch)
        self.assertEqual(arch.count("bbbbbbb2"), 1, "no duplicate on a second pass")

    def test_dry_run_changes_nothing(self):
        self.seed_done()
        before = self.body()
        out = self.run_cli("archive", "--days", "30", "--dry-run").stdout
        self.assertIn("would archive", out)
        self.assertEqual(self.body(), before)
        self.assertFalse(self.archive_file().exists())

    def test_archived_items_do_not_come_back(self):
        self.seed_done()
        self.run_cli("archive", "--days", "30")
        self.run_cli("add", "new work")
        self.assertNotIn("old done", self.body())

    def test_nothing_to_archive_is_a_noop(self):
        self.seed_done()
        self.assertIn("nothing done before", self.run_cli("archive", "--days", "3650").stdout)


class TestImport(Base):
    def test_import_json_rows(self):
        src = self.dir / "rows.json"
        src.write_text(json.dumps([
            {"id": "aaaa1111", "text": "imported one", "priority": "high", "tags": "a,b",
             "created_at": "2026-01-01T10:00:00", "source": "tracker"},
            {"text": "imported two", "status": "done", "tags": ["c"]},
        ]), encoding="utf-8")
        self.run_cli("import-json", str(src))
        one = self.by_text("imported one")
        self.assertEqual((one["priority"], one["tags"], one["created_at"]),
                         ("high", ["a", "b"], "2026-01-01"))
        self.assertEqual(self.by_text("imported two")["status"], "done")

    def test_import_is_idempotent_by_id(self):
        src = self.dir / "rows.json"
        src.write_text(json.dumps({"items": [{"id": "aaaa1111", "text": "once"}]}), encoding="utf-8")
        self.run_cli("import-json", str(src))
        self.run_cli("import-json", str(src))
        self.assertEqual(len([i for i in self.items() if i["text"] == "once"]), 1)


class TestConfig(Base):
    def test_config_file_sets_the_path(self):
        cfg = self.dir / "cfg" / "loose-ends"
        cfg.mkdir(parents=True)
        target = self.dir / "from-config.md"
        (cfg / "config").write_text(f'file = {target}\n# a comment\n', encoding="utf-8")
        e = self.env()
        del e["LOOSE_ENDS_FILE"]
        p = subprocess.run([sys.executable, str(SCRIPT), "path"], env=e,
                           capture_output=True, text=True)
        self.assertEqual(p.stdout.strip(), str(target))

    def test_env_beats_config(self):
        cfg = self.dir / "cfg" / "loose-ends"
        cfg.mkdir(parents=True)
        (cfg / "config").write_text("file = /nope/never.md\n", encoding="utf-8")
        self.assertEqual(self.run_cli("path").stdout.strip(), str(self.file))

    def test_archive_path_override(self):
        e = self.env()
        e["LOOSE_ENDS_ARCHIVE"] = str(self.dir / "custom-archive.md")
        self.file.write_text(
            f"# L\n\n## Done (1)\n\n- [x] `cccc1111` old — _c, {days_ago(90)} → done {days_ago(60)}_\n",
            encoding="utf-8")
        subprocess.run([sys.executable, str(SCRIPT), "archive", "--days", "30"],
                       env=e, capture_output=True, text=True, check=True)
        self.assertTrue((self.dir / "custom-archive.md").exists())


class TestWhoAndProof(Base):
    """The rules that stop an agent clearing the list with busywork."""

    def test_new_item_needs_who_and_done_when(self):
        for extra in ([], ["--who", "agent"], ["--done-when", "x"], ["--who", "agent", "--done-when", "  "]):
            p = self.run_cli("add", "vague thing", *extra, check=False, strict=True)
            self.assertNotEqual(p.returncode, 0, extra)
            self.assertIn("refused", p.stderr)
        self.assertFalse(self.file.exists() and "vague thing" in self.body())

    def test_add_stores_who_and_done_when(self):
        self.run_cli("add", "deploy the app", "--who", "agent", "--done-when", "the server reports v2.3.1", strict=True)
        it = self.by_text("deploy the app")
        self.assertEqual((it["who"], it["done_when"]), ("agent", "the server reports v2.3.1"))
        self.assertIn("(agent) deploy the app", self.body())
        self.assertIn("↳ done when: the server reports v2.3.1", self.body())

    def test_bump_needs_no_gate_and_fills_gaps(self):
        self.file.write_text("## Open\n- [ ] old hand-typed thing\n", encoding="utf-8")
        self.run_cli("add", "old hand-typed thing", strict=True)          # bump: allowed bare
        self.run_cli("add", "old hand-typed thing", "--who", "human", "--done-when", "tires done", strict=True)
        it = self.by_text("old hand-typed thing")
        self.assertEqual((it["who"], it["done_when"], it["count"]), ("human", "tires done", 3))

    def test_done_needs_proof_and_keeps_it(self):
        ident = self.add("ship it")
        p = self.run_cli("done", ident, check=False, strict=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(self.by_text("ship it")["status"], "open")
        self.run_cli("done", ident, "--proof", "commit abc123", strict=True)
        it = self.by_text("ship it")
        self.assertEqual((it["status"], it["proof"]), ("done", "commit abc123"))

    def test_filter_by_who(self):
        self.add("a1", "--who", "agent")
        self.add("j1", "--who", "human")
        self.file.write_text(re.sub(r"## Open \(\d+\)\n", "## Open\n- [ ] untriaged\n", self.body(), count=1),
                             encoding="utf-8")
        out = self.run_cli("list", "--who", "agent").stdout
        self.assertIn("a1", out); self.assertNotIn("j1", out); self.assertNotIn("untriaged", out)
        self.assertIn("untriaged", self.run_cli("list", "--who", "none").stdout)
        ids = [i["text"] for i in json.loads(self.run_cli("json", "--who", "human").stdout)["items"]]
        self.assertEqual(ids, ["j1"])
        self.assertIn("j1", self.run_cli("next", "--who", "human").stdout)

    def test_set_who_and_done_when_replaces(self):
        ident = self.add("x", "--done-when", "first")
        self.run_cli("set", ident, "--who", "decide", "--done-when", "second")
        it = self.by_text("x")
        self.assertEqual((it["who"], it["done_when"]), ("decide", "second"))
        self.assertEqual(self.body().count("done when:"), 1)

    def test_merge_keeps_most_restrictive_who(self):
        base = {"id": "a1b2c3d4", "text": "t", "details": "", "source": "c", "status": "open",
                "priority": "normal", "tags": [], "count": 1, "created_at": TODAY, "done_at": ""}
        a, b = dict(base, who="agent"), dict(base, who="human")
        self.assertEqual(le.merge_item(a, b)["who"], "human")
        self.assertEqual(le.merge_item(b, a)["who"], "human")
        self.assertEqual(le.merge_item(dict(base, who=""), a)["who"], "agent")

    def test_old_lines_still_parse(self):
        self.file.write_text("## Open\n- [ ] `abcdef12` **[high]** legacy item — _claude, 2026-11-01_ #x\n",
                             encoding="utf-8")
        it = self.by_text("legacy item")
        self.assertEqual((it["who"], it["priority"], it["tags"]), ("", "high", ["x"]))


class TestRegressions(Base):
    """One test per bug found after 1.0.0. Each failed before its fix."""

    def test_empty_section_placeholders_do_not_pile_up(self):
        """An empty Done section wrote `_nothing yet_`, the next read filed it as
        stray prose, and every write after that added another `## Notes` copy."""
        for n in range(4):
            self.run_cli("add", f"item {n}")
        body = self.body()
        self.assertEqual(body.count("_nothing yet_"), 1, body)
        self.assertNotIn("## Notes", body)

    def test_already_piled_up_placeholders_are_healed(self):
        self.file.write_text(
            "# L\n\n## Open (0)\n\n_nothing open_\n\n## Done (0)\n\n_nothing yet_\n\n"
            "## Notes\n\n_nothing yet_\n## Notes\n\n_nothing yet_\n## Notes\n\nkeep me\n",
            encoding="utf-8")
        self.run_cli("add", "x")
        body = self.body()
        self.assertEqual(body.count("## Notes"), 1, body)
        self.assertEqual(body.count("_nothing yet_"), 1, body)
        self.assertIn("keep me", body)

    def test_failed_command_leaves_conflict_copy_in_place(self):
        """The copy was renamed to .merged on entry, before anything was
        written. A command that then failed (a mistyped id) dropped its
        items, and `merge` afterwards reported nothing to merge."""
        self.run_cli("add", "base")
        conflict = self.dir / "list.sync-conflict-20260101-120000-ABCDEFG.md"
        conflict.write_text(
            "# L\n\n## Open (1)\n\n- [ ] `12341234` from machine B — _c, 2026-01-01_\n",
            encoding="utf-8")
        p = self.run_cli("done", "zzzzzzzz", check=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertTrue(conflict.exists(), "the copy must wait for a command that succeeds")
        self.run_cli("merge")
        self.assertIn("from machine B", {i["text"] for i in self.items()})
        self.assertTrue(Path(str(conflict) + ".merged").exists())

    def test_tags_that_do_not_fit_the_line_format_are_cleaned(self):
        """`-t "#infra"` was written as `##infra`; the line no longer parsed,
        so the `— _source, date_` metadata was swallowed into the item text."""
        self.run_cli("add", "hash tag", "-t", "#infra")
        self.run_cli("add", "spaced tag", "-t", "two words")
        ident = self.add("set tag")
        self.run_cli("set", ident, "--tag", "c++")
        self.run_cli("add", "trigger a rewrite")
        for text, tags in (("hash tag", ["infra"]), ("spaced tag", ["two-words"]),
                           ("set tag", ["c-"])):
            it = self.by_text(text)          # StopIteration if the text was mangled
            self.assertEqual(it["tags"], tags)
            self.assertEqual(it["source"], "claude")

    def test_source_with_a_comma_round_trips(self):
        self.run_cli("add", "from a tool", "--source", "bot, v2")
        self.run_cli("add", "trigger a rewrite")
        it = self.by_text("from a tool")
        self.assertEqual(it["source"], "bot v2")

    def test_any_line_break_in_text_is_flattened(self):
        """Only \\n was replaced. str.splitlines() also splits on \\r and \\u2028,
        so a pasted carriage return cut the item in two and its tail ended
        up as stray prose under `## Notes`."""
        self.run_cli("add", "first half\rsecond half")
        self.run_cli("add", "para graph")
        self.run_cli("add", "trigger a rewrite")
        texts = {i["text"] for i in self.items()}
        self.assertIn("first half second half", texts)
        self.assertIn("para graph", texts)
        self.assertNotIn("## Notes", self.body())

    def test_identical_handwritten_lines_get_distinct_ids(self):
        """Both bare lines hashed to the same stable id: `done` on it said
        "ambiguous" forever, and the file kept both under one id."""
        self.file.write_text("# L\n\n## Open (2)\n\n- [ ] fix sink\n- [ ] fix sink\n",
                             encoding="utf-8")
        ids = [i["id"] for i in self.items()]
        self.assertEqual(len(ids), 2)
        self.assertEqual(len(set(ids)), 2, ids)
        self.assertEqual(ids, [i["id"] for i in self.items()], "ids must be stable across reads")
        self.run_cli("done", ids[0])
        self.assertEqual(sorted(i["status"] for i in self.items()), ["done", "open"])

    def test_pasted_line_with_a_duplicate_id_is_addressable(self):
        self.file.write_text(
            "# L\n\n## Open (2)\n\n- [ ] `abcdef12` original — _c, 2026-01-01_\n"
            "- [ ] `abcdef12` copy I edited — _c, 2026-01-01_\n", encoding="utf-8")
        self.run_cli("done", "abcdef12")
        self.assertEqual(self.by_text("original")["status"], "done")
        self.assertEqual(self.by_text("copy I edited")["status"], "open")

    def test_import_with_foreign_or_repeated_ids(self):
        """Numeric ids from another tracker were written as `42`, which is not
        an id to the parser, so the line read back with `42` in its text.
        Two rows with one id were both written under it."""
        src = self.dir / "rows.json"
        src.write_text(json.dumps([
            {"id": 42, "text": "numeric id"},
            {"id": "ABC-7", "text": "jira id"},
            {"id": "bbbb2222", "text": "first"},
            {"id": "bbbb2222", "text": "second"},
        ]), encoding="utf-8")
        self.run_cli("import-json", str(src))
        items = self.items()
        texts = sorted(i["text"] for i in items)
        self.assertEqual(texts, ["first", "jira id", "numeric id"])
        self.assertEqual(len({i["id"] for i in items}), 3)
        self.run_cli("import-json", str(src))
        self.assertEqual(len(self.items()), 3, "re-import stays idempotent")

    def test_unticking_a_done_item_by_hand_reopens_it(self):
        """Ticking a box under Open marks it done, but unticking one under
        Done was ignored and the next write ticked it again."""
        self.file.write_text(
            "# L\n\n## Open (0)\n\n## Done (1)\n\n"
            "- [ ] `abcdef12` reopen me — _c, 2026-01-01 → done 2026-01-02_\n",
            encoding="utf-8")
        it = self.by_text("reopen me")
        self.assertEqual((it["status"], it["done_at"]), ("open", ""))
        self.run_cli("add", "trigger a rewrite")
        self.assertIn("- [ ] `abcdef12` reopen me — _c, 2026-01-01_", self.body())

    def test_bare_line_under_done_is_still_done(self):
        self.file.write_text("# L\n\n## Done (1)\n\n- [ ] logged after the fact\n",
                             encoding="utf-8")
        self.assertEqual(self.by_text("logged after the fact")["status"], "done")

    def test_a_section_that_only_starts_with_open_or_done_is_left_alone(self):
        """`## Open questions` matched as the Open section by prefix: its
        heading was dropped and its checkboxes became tasks."""
        notes = ("## Open questions\n\n- [ ] is this a task? no, a question\n\n"
                 "## Done right\n\nsome principles\n")
        self.file.write_text(f"# L\n\n## Open (0)\n\n## Done (0)\n\n{notes}", encoding="utf-8")
        self.assertEqual(self.items(), [])
        self.run_cli("add", "real task")
        body = self.body()
        for ln in notes.splitlines():
            self.assertIn(ln, body)
        self.assertEqual([i["text"] for i in self.items()], ["real task"])

    def test_tool_headings_still_parse(self):
        self.file.write_text("# L\n\n## Open\n\n- [ ] a\n\n## Done (12)\n\n- [x] b\n\n"
                             "## Archive\n\n- [x] c\n", encoding="utf-8")
        got = {i["text"]: i["status"] for i in self.items()}
        self.assertEqual(got, {"a": "open", "b": "done", "c": "done"})

    def test_symlinked_store_is_written_through_not_replaced(self):
        """The atomic os.replace() landed on the symlink itself, turning it into
        a plain file. Every later write went there, never to the synced target."""
        real = self.dir / "synced" / "real.md"
        real.parent.mkdir()
        real.write_text("# L\n\n## Open (0)\n", encoding="utf-8")
        self.file.symlink_to(real)
        self.run_cli("add", "through the link")
        self.assertTrue(self.file.is_symlink(), "the link must survive a write")
        self.assertIn("through the link", real.read_text(encoding="utf-8"))
        # a conflict copy next to the real file is found via the link too
        (real.parent / "real.sync-conflict-20260101-120000-ABCDEFG.md").write_text(
            "# L\n\n## Open (1)\n\n- [ ] `12341234` from the other box — _c, 2026-01-01_\n",
            encoding="utf-8")
        self.run_cli("merge")
        self.assertIn("from the other box", real.read_text(encoding="utf-8"))

    def test_bump_keeps_a_new_note_that_is_a_substring_of_an_old_one(self):
        """The bump skipped any new details found anywhere inside the old ones
        as a substring, so a short, different note was silently dropped."""
        self.run_cli("add", "flaky deploy", "-d", "restart did not help")
        self.run_cli("add", "flaky deploy", "-d", "restart")
        self.run_cli("add", "flaky deploy", "-d", "restart did not help")
        it = self.by_text("flaky deploy")
        self.assertEqual(it["count"], 3)
        self.assertEqual(it["details"], "restart did not help\ndone when: the test says so\nrestart")

    def test_empty_id_matches_nothing(self):
        """"" is a prefix of every id, so `done ""` (an unset shell variable)
        closed the item whenever exactly one was on the list."""
        self.add("the only item")
        p = self.run_cli("done", "", check=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(self.by_text("the only item")["status"], "open")

    def test_id_pasted_with_backticks_or_uppercase_still_matches(self):
        ident = self.add("copy pasted id")
        self.run_cli("done", f"`{ident.upper()}`")
        self.assertEqual(self.by_text("copy pasted id")["status"], "done")

    def test_empty_archive_file_gets_the_archive_header(self):
        """An archive file that existed but was empty (touched, or emptied by
        hand) was stamped with the live list's header and frontmatter."""
        self.file.write_text(
            f"# L\n\n## Done (1)\n\n- [x] `cccc2222` old — _c, {days_ago(90)} → done {days_ago(60)}_\n",
            encoding="utf-8")
        arch = self.dir / "list Archive.md"
        arch.write_text("", encoding="utf-8")
        self.run_cli("archive", "--days", "30")
        body = arch.read_text(encoding="utf-8")
        self.assertIn("name: loose-ends-archive", body)
        self.assertNotIn("name: loose-ends\n", body)
        self.assertIn("cccc2222", body)

    def test_byte_order_mark_does_not_hide_a_leading_open_heading(self):
        """Some Windows editors save with a UTF-8 BOM. Before a leading
        `## Open` it hid the heading, so every item under it was left in the
        header as plain text."""
        self.file.write_text("\ufeff## Open\n\n- [ ] typed on windows\n", encoding="utf-8")
        self.assertEqual(self.by_text("typed on windows")["status"], "open")
        self.run_cli("add", "another")
        body = self.body()
        self.assertEqual(body.count("## Open"), 1)
        self.assertNotIn("\ufeff", body)

    def test_a_trailing_issue_number_on_a_hand_typed_line_stays_text(self):
        """`- [ ] fix issue #42` read `#42` as a tag and cut it off the text."""
        self.file.write_text("## Open\n\n- [ ] fix issue #42\n- [ ] see #7 #infra\n",
                             encoding="utf-8")
        self.assertEqual(self.by_text("fix issue #42")["tags"], [])
        self.assertEqual(self.by_text("see #7")["tags"], ["infra"])
        self.run_cli("add", "something else")           # persists both lines
        self.assertEqual(self.by_text("fix issue #42")["tags"], [])
        self.assertIn("fix issue #42 — _user", self.body())

    def test_a_numeric_tag_the_tool_wrote_still_reads_back_as_a_tag(self):
        self.add("tagged by number", "-t", "2027")
        self.assertEqual(self.by_text("tagged by number")["tags"], ["2027"])

    def config_path(self, text):
        """-> what `path` resolves to under this config, run from another cwd."""
        cfg = self.dir / "cfg" / "loose-ends"
        cfg.mkdir(parents=True, exist_ok=True)
        (cfg / "config").write_text(text, encoding="utf-8")
        e = self.env()
        del e["LOOSE_ENDS_FILE"]
        e["HOME"] = e["USERPROFILE"] = str(self.dir / "home")   # Windows reads USERPROFILE
        elsewhere = self.dir / "elsewhere"
        elsewhere.mkdir(exist_ok=True)
        return subprocess.run([sys.executable, str(SCRIPT), "path"], env=e, cwd=elsewhere,
                              capture_output=True, text=True, check=True).stdout.strip()

    def test_relative_config_path_is_relative_to_home_not_the_cwd(self):
        """`file = Notes/list.md` pointed at a different file in every
        directory the command was run from."""
        self.assertEqual(self.config_path("file = Notes/list.md\n"),
                         str(self.dir / "home" / "Notes" / "list.md"))

    def test_inline_comment_in_config_is_stripped(self):
        self.assertEqual(self.config_path("file = ~/list.md   # the shared one\n"),
                         str(self.dir / "home" / "list.md"))
        self.assertEqual(self.config_path('file = "~/C# notes.md"  # quoted keeps its #\n'),
                         str(self.dir / "home" / "C# notes.md"))

    def seed_archive_conflict(self):
        """-> the conflict copy. The archive holds one item; another machine's
        copy of it holds a different one."""
        self.file.write_text(
            f"# L\n\n## Done (1)\n\n- [x] `dddd0003` to archive — _c, {days_ago(90)} → done {days_ago(60)}_\n",
            encoding="utf-8")
        (self.dir / "list Archive.md").write_text(
            f"## Done (1)\n\n- [x] `dddd0001` archived here — _c, {days_ago(99)} → done {days_ago(98)}_\n",
            encoding="utf-8")
        copy = self.dir / "list Archive.sync-conflict-20260101-120000-ABCDEFG.md"
        copy.write_text(
            f"## Done (1)\n\n- [x] `dddd0002` archived elsewhere — _c, {days_ago(99)} → done {days_ago(97)}_\n",
            encoding="utf-8")
        return copy

    def assert_archive_adopted(self, copy):
        arch = (self.dir / "list Archive.md").read_text(encoding="utf-8")
        self.assertIn("dddd0001", arch)
        self.assertIn("dddd0002", arch, "the other machine's archived item was lost")
        self.assertFalse(copy.exists())
        self.assertTrue(Path(str(copy) + ".merged").exists())

    def test_archive_sync_conflict_is_merged_by_archive(self):
        """Only the live list's conflict copies were ever adopted. An archive
        conflict copy sat there forever and its items never came back."""
        copy = self.seed_archive_conflict()
        self.run_cli("archive", "--days", "30")
        self.assert_archive_adopted(copy)
        self.assertIn("dddd0003", (self.dir / "list Archive.md").read_text(encoding="utf-8"))

    def test_archive_sync_conflict_is_merged_by_merge(self):
        copy = self.seed_archive_conflict()
        self.assertIn("sync-conflict", self.run_cli().stderr, "list warns about it")
        self.run_cli("merge")
        self.assert_archive_adopted(copy)
        self.assertIn("dddd0003", self.body(), "merge does not archive anything")

    def test_add_prints_a_parseable_id_whether_it_adds_or_bumps(self):
        """Scripts (an escalation helper, for one) read the id off `add`. A
        bump must name the existing id the same way, or the caller loses it."""
        first = self.run_cli("add", "same question").stdout
        again = self.run_cli("add", "same question").stdout
        m = re.match(r"added ([0-9a-f]{6,12}): same question$", first.strip())
        self.assertTrue(m, first)
        self.assertRegex(again.strip(), rf"^bumped {m[1]} \(×2\): same question$")


if __name__ == "__main__":
    unittest.main(verbosity=2)
