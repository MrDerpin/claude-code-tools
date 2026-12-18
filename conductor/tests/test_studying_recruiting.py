"""The two work plugins kept on 2026-12-18: Studying (its own folder outside context/: Classes by term, Extracurricular,
Classes/Archive) and Recruiting (what you're recruiting for decides the technicals; drills use the question banks)."""
import json, os
from helpers import ConductorTest


class StudyingFolder(ConductorTest):
    def setUp(self):
        super().setUp()
        self.folder = os.path.join(self.tmp, "Studying")

    def setup_studying(self, *extra):
        return self.cli("plugins", "setup", "studying", "--folder", self.folder, "--year", "2026", *extra)

    def test_semester_setup_makes_the_layout_and_term_folders(self):
        self.setup_studying("--system", "semester", "--summer")
        for sub in ("Classes/Archive", "Extracurricular", "Classes/F26", "Classes/S27", "Classes/Su27"):
            self.assertTrue(os.path.isdir(os.path.join(self.folder, sub)), sub)
        cfg = self.jload(os.path.join(self.home, "config.json"))
        self.assertEqual(cfg["studying_folder"], self.folder)
        self.assertEqual(cfg["study_terms"]["system"], "semester")

    def test_quarters_use_w_for_winter(self):
        self.setup_studying("--system", "quarter")
        self.assertEqual(sorted(os.listdir(os.path.join(self.folder, "Classes"))), ["Archive", "F26", "S27", "W27"])

    def test_a_term_already_archived_is_not_made_again(self):
        os.makedirs(os.path.join(self.folder, "Classes", "Archive", "F26", "SCHM"))
        self.setup_studying("--system", "semester")
        self.assertFalse(os.path.exists(os.path.join(self.folder, "Classes", "F26")))
        self.assertTrue(os.path.isdir(os.path.join(self.folder, "Classes", "S27")))

    def test_setup_never_touches_files_already_there(self):
        mine = os.path.join(self.folder, "Classes", "S27", "FINA 2201", "notes.md")
        self.put(mine, "mine")
        self.setup_studying("--system", "semester")
        self.assertEqual(self.text(mine), "mine")

    def test_plugin_points_at_its_folder_not_a_context_bucket(self):
        self.write_config(studying_folder=self.folder)
        st = {p["id"]: p for p in self.cli_json("plugins", "--json")}["studying"]
        self.assertEqual((st["folder"], st["folder_ready"]), (self.folder, False))
        self.assertEqual(st.get("buckets", []), [])
        self.setup_studying("--system", "semester")
        self.assertTrue({p["id"]: p for p in self.cli_json("plugins", "--json")}["studying"]["folder_ready"])

    def test_bad_system_is_refused(self):
        r = self.cli("plugins", "setup", "studying", "--system", "trimester", "--folder", self.folder, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(self.folder))


class RecruitingSetup(ConductorTest):
    def setUp(self):
        super().setUp()
        self.folder = os.path.join(self.tmp, "Recruiting")
        self.tracker = os.path.join(self.folder, "Technical Prep Items", "Technical Prep.md")

    def plugin(self): return {p["id"]: p for p in self.cli_json("plugins", "--json")}["recruiting"]

    def test_new_user_is_asked_what_they_are_recruiting_for(self):
        p = self.plugin()
        self.assertTrue(p["available"])                    # opens, so its window can ask
        self.assertEqual((p["track"], p["folder_ready"]), ("", False))
        self.assertIn("Investment banking", p["tracks"])
        data = self.cli_json("plugins", "--data", "recruiting")
        self.assertEqual((data["ok"], data["setup"]), (False, True))

    def test_setup_saves_the_track_and_starts_a_tracker_with_its_areas(self):
        self.cli("plugins", "setup", "recruiting", "--track", "Investment banking", "--folder", self.folder)
        cfg = self.jload(os.path.join(self.home, "config.json"))
        self.assertEqual((cfg["recruiting_track"], cfg["recruiting_folder"]), ("Investment banking", self.folder))
        t = self.text(self.tracker)
        self.assertIn("Investment banking", t)
        self.assertIn("LBO", t)
        self.assertIn("socratic-tutor", t)
        p = self.plugin()
        self.assertEqual((p["track"], p["folder_ready"]), ("Investment banking", True))

    def test_a_track_not_on_the_list_still_works(self):
        self.cli("plugins", "setup", "recruiting", "--track", "Restructuring", "--folder", self.folder)
        self.assertIn("Restructuring", self.text(self.tracker))
        self.assertIn("first session", self.text(self.tracker))   # areas get built with the user

    def test_setup_never_overwrites_an_existing_tracker(self):
        self.put(self.tracker, "my levels")
        self.cli("plugins", "setup", "recruiting", "--track", "Equity research", "--folder", self.folder)
        self.assertEqual(self.text(self.tracker), "my levels")

    def test_changing_the_track_keeps_the_folder(self):
        self.write_config(recruiting_folder=self.folder)
        os.makedirs(self.folder)
        self.cli("plugins", "setup", "recruiting", "--track", "Sales and trading")
        self.assertEqual(self.jload(os.path.join(self.home, "config.json"))["recruiting_folder"], self.folder)

    def test_setup_needs_a_track(self):
        r = self.cli("plugins", "setup", "recruiting", "--folder", self.folder, check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(self.folder))

    def test_window_data_carries_the_track(self):
        self.cli("plugins", "setup", "recruiting", "--track", "Equity research", "--folder", self.folder)
        data = self.cli_json("plugins", "--data", "recruiting")
        self.assertEqual(data["track"], "Equity research")
