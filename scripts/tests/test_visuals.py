from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import visuals as v  # noqa: E402
from test_pictures import png  # noqa: E402

CONFIG = {
    "name": "Shop",
    "conversation_language": "it",
    "spec_language": "en",
    "platforms": {
        "ios": {"bundle_id": "com.example.shop", "min_os": "18.0", "simulator": "iPhone 17"},
        "android": {"application_id": "com.example.shop", "min_sdk": 26, "avd": "Pixel_9_API_36"},
    },
}
FEATURE = """# F-001 Cart

### SC-001 The app launches
- Then: `app.root` is visible

### SC-002 The cart lists what I added
- Given: "Milk" in the cart
- When: I open `cart`
- Then: `cart.items` contains "Milk"
- Reference: cart.full.light
"""
LAYOUT = """# Cart

The title is at the top and stays there. The list scrolls.

| Reference | Platforms | Device | Source |
|---|---|---|---|
| `cart.full.light` | all | 393 x 852 | captured |
"""
TOKENS = '{"name": "Shop"}\n'


def picture(shade):
    return png(20, 20, lambda x, y: (shade, shade, shade))


WHITE, GREY, BLACK = picture(255), picture(128), picture(0)


class VisualsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name).resolve()
        self.write("multipla.json", json.dumps(CONFIG))
        self.write("spec/features/F-001-cart.md", FEATURE)
        self.write("spec/brand/tokens.json", TOKENS)

    def write(self, name, content):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
        return path

    def with_references(self, layout=LAYOUT, picture=WHITE):
        self.write("spec/ui/cart.md", layout)
        if picture is not None:
            self.write("spec/ui/cart/full.light.png", picture)

    def capture(self, key, content=GREY, name="cart.full.light"):
        return self.write("%s/build/captures/%s.png" % (key, name), content)

    def run_script(self, *arguments):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = v.main([str(self.repo)] + list(arguments))
        self.err = err.getvalue()
        return code, out.getvalue()

    def statuses(self, name="cart.full.light"):
        state = v.build_state(self.repo)
        return {p.key: state.cells[name, p.key].status for p in state.platforms}

    def approve_everywhere(self):
        self.capture("ios")
        self.capture("android")
        code, _ = self.run_script(
            "--approve", "ios", "cart.full.light", "--approve", "android", "cart.full.light"
        )
        self.assertEqual(code, 0, self.err)

    def broken(self, *fragments):
        code, out = self.run_script()
        self.assertEqual(code, 2, out)
        for fragment in fragments:
            self.assertIn(fragment, self.err)


class StatesTest(VisualsTest):
    def test_a_repository_without_references_has_nothing_to_approve(self):
        self.write("spec/features/F-001-cart.md", FEATURE.replace("- Reference: cart.full.light\n", ""))
        code, out = self.run_script()
        self.assertEqual(code, 0)
        self.assertIn("no visual references", out)
        self.assertFalse((self.repo / "trace").exists())

    def test_a_picture_of_its_own_breaks_no_repository_without_references(self):
        self.write("spec/features/F-001-cart.md", FEATURE.replace("- Reference: cart.full.light\n", ""))
        self.write("spec/ui/sketches/first-idea.png", WHITE)
        code, out = self.run_script()
        self.assertEqual(code, 0, self.err)
        self.assertIn("no visual references", out)

    def test_a_reference_is_missing_until_a_run_leaves_its_capture(self):
        self.with_references()
        self.capture("ios")
        self.assertEqual(self.statuses(), {"ios": v.TO_REVIEW, "android": v.MISSING})
        code, out = self.run_script()
        self.assertEqual(code, 1)
        self.assertIn("| `cart.full.light` | to review | missing |", out)
        self.assertIn("- Android, `cart.full.light`: the last test run left no capture", out)

    def test_a_reference_no_scenario_names_is_missing(self):
        self.with_references()
        self.write("spec/features/F-001-cart.md", FEATURE.replace("- Reference: cart.full.light\n", ""))
        self.capture("ios")
        self.assertEqual(self.statuses()["ios"], v.MISSING)
        self.assertIn("no scenario of this platform names it", self.run_script()[1])

    def test_a_capture_older_than_the_code_does_not_count(self):
        self.with_references()
        self.capture("ios")
        self.write("ios/build/test-results.json", '{"testNodes": []}')
        test = self.write("ios/UITests/CartUITests.swift", "func test_SC002_cart() {}")
        os.utime(str(self.repo / "ios/build/test-results.json"), (1, 1))
        self.assertEqual(self.statuses()["ios"], v.MISSING)
        self.assertIn("older than " + test.relative_to(self.repo).as_posix(), self.run_script()[1])

    def test_a_reference_for_one_platform_does_not_apply_to_the_other(self):
        self.with_references(LAYOUT.replace("| all |", "| ios |"))
        self.capture("ios")
        self.assertEqual(self.statuses(), {"ios": v.TO_REVIEW, "android": v.NOT_APPLICABLE})

    def test_a_contract_without_captures_leaves_the_reference_missing(self):
        config = json.loads(json.dumps(CONFIG))
        config["platforms"] = {"cli": {"label": "Terminal", "built_with": "Python", "contract": {
            "tests": "cli/tests/*.py", "test_name": r"def (test_\w+)", "results": "cli/build/results",
            "results_format": "junit", "logs": ["cli/build/test.log"]}}}
        self.write("multipla.json", json.dumps(config))
        self.with_references()
        self.assertEqual(self.statuses(), {"cli": v.MISSING})
        self.assertIn("names no captures folder", self.run_script()[1])
        config["platforms"]["cli"]["contract"]["captures"] = "cli/build/captures"
        self.write("multipla.json", json.dumps(config))
        self.capture("cli")
        self.assertEqual(self.statuses(), {"cli": v.TO_REVIEW})

    def test_the_list_gives_a_digest_that_follows_the_capture(self):
        self.with_references()
        digests = []
        for content in (GREY, BLACK, GREY):
            self.capture("ios", content)
            digests.append(re.search(r"digest `([0-9a-f]{8})`", self.run_script()[1]).group(1))
        self.assertEqual(digests[0], hashlib.sha256(GREY).hexdigest()[:8])
        self.assertNotEqual(digests[0], digests[1])
        self.assertEqual(digests[0], digests[2])

    def test_the_labels_follow_the_spec_language(self):
        self.write("multipla.json", json.dumps(dict(CONFIG, spec_language="it")))
        self.write("spec/features/F-001-cart.md", FEATURE.replace("- Reference:", "- Riferimento:"))
        self.with_references()
        self.capture("ios")
        self.assertIn("| `cart.full.light` | da rivedere | manca |", self.run_script()[1])


class ApprovalTest(VisualsTest):
    def test_an_approved_capture_is_kept_with_its_record(self):
        self.with_references()
        self.approve_everywhere()
        self.assertEqual((self.repo / "trace/ui/ios/cart.full.light.png").read_bytes(), GREY)
        records = json.loads((self.repo / "trace/ui/approved.json").read_text())
        self.assertEqual(sorted(records["cart.full.light"]), ["android", "ios"])
        self.assertEqual(self.run_script()[0], 0)

    def test_an_approval_lapses_when_the_screen_changes(self):
        self.with_references()
        self.approve_everywhere()
        self.capture("ios", BLACK)
        self.assertEqual(self.statuses(), {"ios": v.CHANGED, "android": v.APPROVED})

    def test_an_approval_lapses_when_what_it_was_given_for_changes(self):
        for name, content in [
            ("spec/ui/cart.md", LAYOUT.replace("stays there", "scrolls away")),
            ("spec/ui/cart/full.light.png", BLACK),
            ("spec/brand/tokens.json", '{"name": "Store"}'),
        ]:
            self.with_references()
            self.write("spec/brand/tokens.json", TOKENS)
            self.approve_everywhere()
            self.write(name, content)
            self.assertEqual(self.statuses(), {"ios": v.CHANGED, "android": v.CHANGED}, name)

    def test_an_approval_survives_another_row_in_the_table(self):
        self.with_references()
        self.approve_everywhere()
        self.write("spec/ui/cart.md", LAYOUT + "| `cart.empty.light` | all | 393 x 852 | captured |\n")
        self.write("spec/ui/cart/empty.light.png", WHITE)
        self.assertEqual(self.statuses(), {"ios": v.APPROVED, "android": v.APPROVED})

    def test_nothing_is_approved_without_a_capture(self):
        self.with_references()
        code, _ = self.run_script("--approve", "ios", "cart.full.light")
        self.assertEqual(code, 1)
        self.assertIn("cart.full.light on ios was not approved", self.err)
        self.assertFalse((self.repo / "trace/ui/ios").exists())

    def test_a_wrong_name_is_refused_before_anything_is_recorded(self):
        self.with_references()
        self.capture("ios")
        for arguments in (["web", "cart.full.light"], ["ios", "cart.full.dark"], ["ios"]):
            code, _ = self.run_script("--approve", "ios", "cart.full.light", "--approve", *arguments)
            self.assertEqual(code, 2, arguments)
            self.assertFalse((self.repo / v.RECORDS).exists(), arguments)

    def test_a_broken_record_is_reported(self):
        self.with_references()
        for content in ("{", "[]", '{"cart.full.light": "ios"}'):
            self.write("trace/ui/approved.json", content)
            self.broken("trace/ui/approved.json")


class PageTest(VisualsTest):
    def page(self):
        self.run_script()
        return (self.repo / v.PAGE).read_text(encoding="utf-8")

    def test_the_page_shows_the_pairs_to_review_side_by_side(self):
        self.with_references()
        self.capture("ios")
        page = self.page()
        self.assertIn('src="../../spec/ui/cart/full.light.png"', page)
        self.assertIn('src="../../ios/build/captures/cart.full.light.png"', page)
        self.assertNotIn("android/build", page)
        self.assertIn("review.html", (self.repo / "trace/ui/.gitignore").read_text().split())

    def test_the_page_goes_away_when_nothing_is_left_to_review(self):
        self.with_references()
        self.capture("ios")
        self.page()
        self.approve_everywhere()
        self.assertFalse((self.repo / v.PAGE).exists())

    def test_a_difference_is_shown_until_the_capture_changes(self):
        self.with_references()
        self.capture("ios")
        for _ in range(2):
            self.run_script("--note", "ios", "cart.full.light", "the title is <bold>")
        self.assertEqual(self.page().count("the title is &lt;bold&gt;"), 1)
        self.capture("ios", BLACK)
        self.assertNotIn("the title is", self.page())

    def test_a_reconstructed_reference_is_shown_with_its_layout(self):
        self.with_references(LAYOUT.replace("captured", "reconstructed"), picture=None)
        self.capture("ios")
        self.assertIn("reference none, capture `ios/build/captures/", self.run_script()[1])
        page = self.page()
        self.assertIn("There is no picture of this one", page)
        self.assertIn("The title is at the top and stays there.", page)


class SupersedeTest(VisualsTest):
    def test_the_approved_look_becomes_the_reference_of_its_platform_only(self):
        self.with_references()
        self.approve_everywhere()
        code, _ = self.run_script("--supersede", "cart.full.light")
        self.assertEqual(code, 1, self.err)
        text = (self.repo / "spec/ui/cart.md").read_text(encoding="utf-8")
        self.assertIn("| `cart.full.light` | all | 393 x 852 | superseded |", text)
        self.assertEqual(self.statuses(), {"ios": v.CHANGED, "android": v.CHANGED})
        self.capture("ios", BLACK)
        self.run_script("--approve", "ios", "cart.full.light")
        self.assertEqual((self.repo / "spec/ui/cart/full.light.ios.png").read_bytes(), BLACK)
        self.assertFalse((self.repo / "spec/ui/cart/full.light.android.png").exists())
        self.assertEqual(self.statuses(), {"ios": v.APPROVED, "android": v.CHANGED})

    def test_superseding_again_drops_the_look_of_every_platform(self):
        self.with_references(LAYOUT.replace("captured", "superseded"), picture=None)
        self.approve_everywhere()
        self.assertTrue((self.repo / "spec/ui/cart/full.light.ios.png").is_file())
        self.run_script("--supersede", "cart.full.light")
        self.assertFalse((self.repo / "spec/ui/cart/full.light.ios.png").exists())
        self.assertEqual(self.statuses(), {"ios": v.CHANGED, "android": v.CHANGED})


class BrokenReferencesTest(VisualsTest):
    def test_a_row_that_cannot_be_understood_is_reported(self):
        for old, new, fragment in [
            ("cart.full.light", "cart.full", "<screen>.<state>.<light or dark>"),
            ("cart.full.light", "basket.full.light", "belongs in basket.md"),
            ("captured", "drawn", "the source of cart.full.light"),
            ("| all |", "| web |", "platforms of this app"),
            ("| all |", "|  |", "platforms of this app"),
        ]:
            self.with_references(LAYOUT.replace(old, new))
            self.broken(fragment)

    def test_a_reference_written_twice_is_reported(self):
        self.with_references(LAYOUT + LAYOUT.splitlines()[-1] + "\n")
        self.broken("cart.full.light is there twice")

    def test_a_captured_reference_needs_its_picture(self):
        self.with_references(picture=None)
        self.broken("cart.full.light has no picture: spec/ui/cart/full.light.png")

    def test_each_platform_can_have_a_picture_of_its_own(self):
        self.with_references(picture=None)
        self.write("spec/ui/cart/full.light.ios.png", WHITE)
        self.broken("cart.full.light has no picture")
        self.write("spec/ui/cart/full.light.android.png", BLACK)
        self.capture("android")
        self.assertIn("reference `spec/ui/cart/full.light.android.png`", self.run_script()[1])

    def test_a_picture_without_a_reference_is_reported(self):
        self.with_references()
        self.write("spec/ui/cart/ful.dark.png", WHITE)
        self.broken("spec/ui/cart/ful.dark.png belongs to no reference")

    def test_a_scenario_that_names_an_unknown_reference_is_reported(self):
        self.with_references()
        self.write("spec/features/F-001-cart.md", FEATURE + "- Reference: cart.empty.light\n")
        self.broken("SC-002 names an unknown reference: cart.empty.light")


class ReviewFixesTest(VisualsTest):
    def test_superseding_an_approved_reconstructed_reference_makes_it_change(self):
        self.with_references(LAYOUT.replace("captured", "reconstructed"), picture=None)
        self.approve_everywhere()
        code, _ = self.run_script("--supersede", "cart.full.light")
        self.assertEqual(code, 1, self.err)
        self.assertEqual(self.statuses(), {"ios": v.CHANGED, "android": v.CHANGED})

    def test_changing_the_device_makes_an_approval_lapse(self):
        self.with_references()
        self.approve_everywhere()
        self.write("spec/ui/cart.md", LAYOUT.replace("393 x 852", "390 x 844"))
        self.assertEqual(self.statuses(), {"ios": v.CHANGED, "android": v.CHANGED})

    def test_a_change_of_another_table_makes_an_approval_lapse(self):
        other = LAYOUT + "\n| Element | Place |\n|---|---|\n| Title | Top |\n"
        self.with_references(other)
        self.approve_everywhere()
        self.write("spec/ui/cart.md", other.replace("| Title | Top |", "| Title | Bottom |"))
        self.assertEqual(self.statuses(), {"ios": v.CHANGED, "android": v.CHANGED})

    def test_another_table_is_shown_on_the_page_of_a_reconstructed_reference(self):
        other = LAYOUT.replace("captured", "reconstructed") + "\n| Element | Place |\n|---|---|\n| Title | Top |\n"
        self.with_references(other, picture=None)
        self.capture("ios")
        self.run_script()
        page = (self.repo / v.PAGE).read_text(encoding="utf-8")
        self.assertIn("| Element | Place |", page)
        self.assertIn("| Title | Top |", page)


class BrokenTablesTest(VisualsTest):
    def test_a_row_without_backticks_is_reported_with_its_line(self):
        self.with_references(LAYOUT.replace("`cart.full.light`", "cart.full.light"))
        self.broken("spec/ui/cart.md line 7")

    def test_a_row_with_three_or_five_cells_is_reported_with_its_line(self):
        for row in ["| `cart.full.light` | all | captured |", "| `cart.full.light` | all | 393 x 852 | captured | x |"]:
            self.with_references(LAYOUT.replace("| `cart.full.light` | all | 393 x 852 | captured |", row))
            self.broken("spec/ui/cart.md line 7")

    def test_a_scenario_naming_a_reference_without_spec_ui_is_reported(self):
        self.write("spec/features/F-001-cart.md", FEATURE)
        self.broken("SC-002 names an unknown reference: cart.full.light")


class SupersedeNamesTest(VisualsTest):
    def test_a_wrong_name_changes_nothing(self):
        self.with_references()
        self.approve_everywhere()
        before = (self.repo / "spec/ui/cart.md").read_text(encoding="utf-8")
        code, _ = self.run_script("--supersede", "cart.full.light", "cart.empty.light")
        self.assertEqual(code, 2)
        self.assertIn("cart.empty.light is not a reference", self.err)
        self.assertEqual((self.repo / "spec/ui/cart.md").read_text(encoding="utf-8"), before)


class ReconstructedPictureTest(VisualsTest):
    def test_a_picture_of_a_reconstructed_reference_is_reported(self):
        self.with_references(LAYOUT.replace("captured", "reconstructed"), picture=WHITE)
        self.broken("spec/ui/cart/full.light.png", "the source should be `captured`")

    def test_a_picture_of_one_platform_is_reported_too(self):
        self.with_references(LAYOUT.replace("captured", "reconstructed"), picture=None)
        self.write("spec/ui/cart/full.light.ios.png", WHITE)
        self.broken("spec/ui/cart/full.light.ios.png", "`captured`", "`superseded`")


class NewPictureTest(VisualsTest):
    """What the user decides later replaces what was approved before, and never quietly."""

    SHARED = "spec/ui/cart/full.light.png"
    ASIDE = "spec/ui/cart/full.light.superseded.png"
    IOS = "spec/ui/cart/full.light.ios.png"
    ANDROID = "spec/ui/cart/full.light.android.png"

    def exists(self, name):
        return (self.repo / name).exists()

    def change_the_look(self):
        """A look changed in words and approved: every platform has a picture of its own."""
        self.with_references()
        self.approve_everywhere()
        self.run_script("--supersede", "cart.full.light")
        self.approve_everywhere()
        self.assertTrue(self.exists(self.IOS) and self.exists(self.ANDROID))

    def test_the_picture_set_aside_is_kept_under_a_name_that_says_so(self):
        self.with_references()
        self.assertEqual(self.run_script("--supersede", "cart.full.light")[0], 1, self.err)
        self.assertFalse(self.exists(self.SHARED))
        self.assertEqual((self.repo / self.ASIDE).read_bytes(), WHITE)
        self.capture("ios")
        self.assertIn("`ios` `cart.full.light`: reference none", self.run_script()[1])

    def test_a_new_picture_replaces_the_look_every_platform_had(self):
        self.change_the_look()
        self.assertEqual(self.run_script("--supersede", "cart.full.light")[0], 1, self.err)
        self.write(self.SHARED, BLACK)
        page = self.repo / "spec/ui/cart.md"
        page.write_text(page.read_text(encoding="utf-8").replace("superseded", "captured"), encoding="utf-8")
        code, out = self.run_script()
        self.assertEqual(code, 1, self.err)
        self.assertEqual(self.statuses(), {"ios": v.CHANGED, "android": v.CHANGED})
        self.assertEqual(out.count("reference `%s`" % self.SHARED), 2)
        self.approve_everywhere()
        self.assertFalse(self.exists(self.IOS))
        self.assertEqual((self.repo / self.SHARED).read_bytes(), BLACK)

    def test_a_new_picture_put_beside_a_superseded_reference_is_reported(self):
        self.change_the_look()
        self.write(self.SHARED, BLACK)
        self.broken(self.SHARED, "`captured`", self.IOS, self.ANDROID)
        # What the message asks for is enough.
        (self.repo / self.IOS).unlink()
        (self.repo / self.ANDROID).unlink()
        self.write("spec/ui/cart.md", LAYOUT)
        self.assertEqual(self.run_script()[0], 1, self.err)
        self.assertEqual(self.statuses(), {"ios": v.CHANGED, "android": v.CHANGED})

    def test_a_new_picture_is_reported_before_the_new_look_is_approved(self):
        self.with_references()
        self.run_script("--supersede", "cart.full.light")
        self.write(self.SHARED, BLACK)
        self.broken(self.SHARED, "`captured`")

    def test_a_new_picture_of_one_platform_touches_that_platform_only(self):
        self.change_the_look()
        self.write(self.IOS, BLACK)
        self.assertEqual(self.statuses(), {"ios": v.CHANGED, "android": v.APPROVED})
        self.assertIn("`ios` `cart.full.light`: reference `%s`" % self.IOS, self.run_script()[1])
        self.assertEqual(self.run_script("--approve", "ios", "cart.full.light")[0], 0, self.err)
        self.assertEqual((self.repo / self.IOS).read_bytes(), GREY)

    def test_one_platform_can_leave_the_shared_picture(self):
        self.with_references()
        self.approve_everywhere()
        self.write(self.IOS, BLACK)
        self.assertEqual(self.statuses(), {"ios": v.CHANGED, "android": v.APPROVED})
        self.assertEqual(self.run_script("--approve", "ios", "cart.full.light")[0], 0, self.err)
        self.assertEqual((self.repo / self.IOS).read_bytes(), BLACK)


class KeptNotesTest(VisualsTest):
    def test_a_note_on_an_approved_capture_is_kept_out_of_git(self):
        self.with_references()
        self.approve_everywhere()
        self.run_script("--note", "ios", "cart.full.light", "the title is bold")
        self.assertIn("notes.json", (self.repo / "trace/ui/.gitignore").read_text().split())

    def test_recording_a_note_succeeds_while_the_look_is_not_approved(self):
        self.with_references()
        self.capture("ios")
        code, out = self.run_script("--note", "ios", "cart.full.light", "the title is bold")
        self.assertEqual(code, 0, self.err)
        self.assertIn("cart.full.light", out)
        self.assertIn("the title is bold", (self.repo / v.NOTES).read_text(encoding="utf-8"))
        self.assertEqual(self.run_script()[0], 1)

    def test_a_note_that_cannot_be_recorded_is_an_error(self):
        self.with_references()
        self.capture("ios")
        for key, name in [("ios", "cart.empty.light"), ("web", "cart.full.light"), ("android", "cart.full.light")]:
            code, _ = self.run_script("--note", key, name, "the title is bold")
            self.assertEqual(code, 2, (key, name))
        self.assertFalse((self.repo / v.NOTES).exists())

    def test_one_note_that_cannot_be_recorded_keeps_every_note_out(self):
        self.with_references()
        self.capture("ios")
        good = ["--note", "ios", "cart.full.light", "the title is bold"]
        for key, name in [("ios", "cart.empty.light"), ("android", "cart.full.light")]:
            code, _ = self.run_script(*good, "--note", key, name, "the icon is larger")
            self.assertEqual(code, 2, (key, name))
            self.assertFalse((self.repo / v.NOTES).exists(), (key, name))

    def test_several_notes_are_recorded_in_one_call(self):
        self.with_references()
        self.capture("ios")
        self.capture("android")
        code, _ = self.run_script(
            "--note", "ios", "cart.full.light", "the title is bold",
            "--note", "ios", "cart.full.light", "the icon is larger",
            "--note", "android", "cart.full.light", "the title is thin",
        )
        self.assertEqual(code, 0, self.err)
        kept = v.read_notes(self.repo)["cart.full.light"]
        self.assertEqual(kept["ios"]["notes"], ["the title is bold", "the icon is larger"])
        self.assertEqual(kept["android"]["notes"], ["the title is thin"])

    def test_a_note_beside_another_action_keeps_the_code_of_the_look(self):
        self.with_references()
        self.capture("ios")
        note = ["--note", "ios", "cart.full.light", "the title is bold"]
        self.assertEqual(self.run_script(*note, "--approve", "ios", "cart.full.light")[0], 1)
        self.assertEqual(self.run_script(*note, "--supersede", "cart.full.light")[0], 1)

    def test_a_malformed_note_is_reported_with_its_file(self):
        self.with_references()
        self.capture("ios")
        for content in [
            '{"cart.full.light": {"ios": "x"}}',
            '{"cart.full.light": {"ios": {"capture": "abc"}}}',
            '{"cart.full.light": {"ios": {"capture": "abc", "notes": "text"}}}',
            "{",
        ]:
            self.write("trace/ui/notes.json", content)
            self.broken("trace/ui/notes.json")


class LayoutWithoutReferencesTest(VisualsTest):
    def test_a_layout_without_references_is_valid_and_contributes_nothing(self):
        self.with_references()
        self.write("spec/ui/settings.md", "# Settings\n\nJust words.\n")
        self.write("spec/ui/README.md", "Read me.\n")
        self.write("spec/ui/tabs.md", "# Tabs\n\n| Reference | Platforms | Device | Source |\n|---|---|---|---|\n")
        self.capture("ios")
        code, _ = self.run_script()
        self.assertEqual(code, 1)
        self.assertEqual(self.err, "")
        self.assertEqual(self.statuses(), {"ios": v.TO_REVIEW, "android": v.MISSING})


class OrdinaryTablesTest(VisualsTest):
    def assert_ordinary(self, table):
        self.with_references(LAYOUT.replace("captured", "reconstructed"), picture=None)
        self.write("spec/ui/cart.md", self.layout_with(table))
        self.capture("ios")
        code, _ = self.run_script()
        self.assertEqual(code, 1, self.err)
        self.assertEqual(self.err, "")
        page = (self.repo / v.PAGE).read_text(encoding="utf-8")
        for line in table.splitlines():
            self.assertIn(line, page)

    def layout_with(self, table):
        return LAYOUT.replace("captured", "reconstructed") + "\n" + table

    def test_a_state_column_with_a_reference_in_the_second_cell_is_text(self):
        self.assert_ordinary("| State | Reference |\n|---|---|\n| Full | `cart.full.light` |\n")

    def test_a_reference_column_with_a_sentence_is_text(self):
        self.assert_ordinary("| Reference | What to look at |\n|---|---|\n| `cart.full.light` | the title |\n")

    def test_a_name_of_a_setting_is_text(self):
        self.assert_ordinary("| Element | Place |\n|---|---|\n| settings.theme.dark | top |\n")

    def test_a_source_word_in_a_two_column_table_is_text(self):
        self.assert_ordinary("| Payment | Label |\n|---|---|\n| paid | captured |\n")

    def test_a_four_column_table_of_element_identifiers_is_text(self):
        self.assert_ordinary(
            "| Element | Place | Side | Style |\n|---|---|---|---|\n| `cart.title` | top | left | bold |\n"
        )


class ScenarioTextTest(VisualsTest):
    def test_a_reference_line_is_text_in_a_repository_without_references(self):
        self.write("spec/features/F-001-cart.md", FEATURE.replace("- Reference: cart.full.light", "- Reference: ticket 12"))
        code, out = self.run_script()
        self.assertEqual(code, 0, self.err)
        self.assertIn("no visual references", out)

    def test_an_unknown_name_is_an_error_when_there_are_references(self):
        self.with_references()
        self.write("spec/features/F-001-cart.md", FEATURE.replace("- Reference: cart.full.light", "- Reference: ticket 12"))
        self.broken("SC-002 names an unknown reference: ticket 12")


if __name__ == "__main__":
    unittest.main()
