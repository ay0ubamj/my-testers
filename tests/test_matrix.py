"""scripts/matrix.py (one job per persona), personas.json, and the workflow that reads both."""
import collections
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PERSONAS = json.loads((ROOT / "personas.json").read_text(encoding="utf-8"))
WORKFLOW = (ROOT / ".github/workflows/agent-testers.yml").read_text(encoding="utf-8")
# Values `xcrun simctl ui <udid> content_size` accepts
IOS_TEXT_SIZES = {"extra-small", "small", "medium", "large", "extra-large", "extra-extra-large",
                  "extra-extra-extra-large", "accessibility-medium", "accessibility-large",
                  "accessibility-extra-large", "accessibility-extra-extra-large",
                  "accessibility-extra-extra-extra-large"}
COLOR_FILTERS = ("protanopia", "deuteranopia", "tritanopia")
NETWORK_CONDITIONS = ("slow", "flaky")
# Locales of the Moroccan persona set: Darija and Modern Standard Arabic share ar-MA
# (there is no code for Darija), French as used in Morocco, and English.
LOCALES = {"ar-MA", "fr-MA", "en-US", "en-GB"}
# Morocco with Western Sahara, where Laayoune and Dakhla sit
MOROCCO = {"lat": (20.5, 36.1), "lon": (-17.3, -0.8)}
# `avdmanager list device -c` ids. An unknown one is not an error: the workflow falls back
# to pixel_6 and only says so in the job summary, so a typo would silently change the screen.
ANDROID_PROFILES = {
    "Nexus 4", "Nexus 5", "Nexus 5X", "Nexus 6", "Nexus 6P", "Nexus 7", "Nexus 9", "Nexus 10",
    "pixel", "pixel_2", "pixel_3", "pixel_3a", "pixel_4", "pixel_4a", "pixel_5", "pixel_6",
    "pixel_6_pro", "pixel_7", "pixel_7_pro", "pixel_8", "pixel_8_pro", "pixel_9", "pixel_9_pro",
    "pixel_c", "pixel_fold", "pixel_tablet", "small_phone", "medium_phone", "medium_tablet",
}
# Simulator models of the Xcode the macos-15 runner picks. An unknown one is not an error either:
# scripts/ios/create_sim.py falls back to the newest model of the same family.
IOS_MODELS = {
    "iPhone SE (2nd generation)", "iPhone SE (3rd generation)", "iPhone 11", "iPhone 12",
    "iPhone 13 mini", "iPhone 13", "iPhone 14", "iPhone 14 Plus", "iPhone 15", "iPhone 15 Plus",
    "iPhone 15 Pro", "iPhone 15 Pro Max", "iPhone 16e", "iPhone 16", "iPhone 16 Plus",
    "iPhone 16 Pro", "iPhone 16 Pro Max", "iPad (10th generation)", "iPad mini (A17 Pro)",
    "iPad Air 11-inch (M2)", "iPad Air 13-inch (M2)", "iPad Pro 11-inch (M4)", "iPad Pro 13-inch (M4)",
}
# Small phones and tablets, so one of each is always in the set
ANDROID_SMALL = {"Nexus 4", "Nexus 5", "Nexus 5X", "pixel_2", "pixel_3", "pixel_3a", "small_phone"}
ANDROID_TABLETS = {"Nexus 7", "Nexus 9", "Nexus 10", "pixel_c", "pixel_tablet", "medium_tablet"}


def matrix(platform, personas, cwd=ROOT):
    env = dict(os.environ, PLATFORM=platform, PERSONAS=personas)
    return subprocess.run([sys.executable, str(ROOT / "scripts/matrix.py")], cwd=cwd, env=env, capture_output=True, text=True)


def rows(platform, personas, cwd=ROOT):
    out = matrix(platform, personas, cwd=cwd)
    if out.returncode:
        raise AssertionError(out.stderr)
    key, _, value = out.stdout.strip().partition("=")
    assert key == platform, out.stdout
    return json.loads(value)


def job(name):
    """Text of one job of the workflow, up to the next job."""
    return re.search(rf"\n  {name}:\n(.*?)(?=\n  [a-z-]+:\n|\Z)", WORKFLOW, re.S).group(1)


class Matrix(unittest.TestCase):
    def test_all_takes_every_persona_of_the_platform(self):
        for platform in ("android", "ios", "web"):
            expected = [p["id"] for p in PERSONAS if p["platform"] == platform]
            self.assertEqual([r["persona"] for r in rows(platform, "all")], expected)

    def test_none_and_empty_skip_the_platform(self):
        self.assertEqual(rows("ios", "none"), [])
        self.assertEqual(rows("android", ""), [])

    def test_names_keep_their_order_and_spaces_are_ignored(self):
        names = [p["id"] for p in PERSONAS if p["platform"] == "android"][:3]
        self.assertEqual([r["persona"] for r in rows("android", " , ".join(reversed(names)))], names[::-1])

    def test_unknown_persona_stops_the_run(self):
        out = matrix("android", "nobody")
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("Unknown personas: ['nobody']", out.stderr)

    def test_persona_of_the_other_platform_stops_the_run(self):
        ios_one = next(p["id"] for p in PERSONAS if p["platform"] == "ios")
        out = matrix("android", ios_one)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn(ios_one, out.stderr)

    def test_accessibility_settings_default_to_off(self):
        ids = {"android": [], "ios": [], "web": []}
        for p in PERSONAS:
            d = p["device"]
            if not d.get("increase_contrast") and not d.get("reduce_motion") and not d.get("color_filter") and not d.get("network"):
                ids[p["platform"]].append(p["id"])
        for platform in ("android", "ios", "web"):
            if not ids[platform]:   # no persona on that platform
                continue
            for row in rows(platform, ids[platform][0]):
                self.assertEqual(row["increase_contrast"], "false")
                self.assertEqual(row["color_filter"], "")
                if platform == "android":
                    self.assertEqual(row["network"], "")
                if platform in ("ios", "web"):
                    self.assertEqual(row["reduce_motion"], "false")

    def test_accessibility_settings_reach_the_row(self):
        saw_color_filter = False
        for p in PERSONAS:
            d = p["device"]
            if not (d.get("increase_contrast") or d.get("reduce_motion") or d.get("color_filter")):
                continue
            with self.subTest(p["id"]):
                row = rows(p["platform"], p["id"])[0]
                self.assertEqual(row["increase_contrast"], "true" if d.get("increase_contrast") else "false")
                self.assertEqual(row["color_filter"], d.get("color_filter", ""))
                if p["platform"] in ("ios", "web"):
                    self.assertEqual(row["reduce_motion"], "true" if d.get("reduce_motion") else "false")
                if d.get("color_filter"):
                    saw_color_filter = True
        self.assertTrue(saw_color_filter, "expected at least one persona with color_filter")

    def test_color_filter_values_work_across_platforms_and_reject_bad_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            pfile = Path(tmp) / "personas.json"
            samples = [
                {"id": f"{plat}_{f}", "platform": plat, "device": {"color_filter": f}}
                for plat in ("android", "ios", "web")
                for f in COLOR_FILTERS
            ] + [
                {"id": "a_bad", "platform": "android", "device": {"color_filter": "monochrome"}},
                {"id": "a_int", "platform": "android", "device": {"color_filter": 0}},
                {"id": "i_bad", "platform": "ios", "device": {"color_filter": "grayscale"}},
            ]
            pfile.write_text(json.dumps(samples), encoding="utf-8")
            for plat in ("android", "ios", "web"):
                for f in COLOR_FILTERS:
                    row = rows(plat, f"{plat}_{f}", cwd=tmp)[0]
                    self.assertEqual(row["color_filter"], f)
            for plat, pid in (("android", "a_bad"), ("android", "a_int"), ("ios", "i_bad")):
                out = matrix(plat, pid, cwd=tmp)
                self.assertNotEqual(out.returncode, 0)
                self.assertIn("Unknown color_filter", out.stderr)

    def test_run_scripts_apply_the_accessibility_settings(self):
        ios = (ROOT / "scripts/ios/run_agent.sh").read_text(encoding="utf-8")
        android = (ROOT / "scripts/android/run_agent.sh").read_text(encoding="utf-8")
        web_run = (ROOT / "scripts/web/run_agent.sh").read_text(encoding="utf-8")
        self.assertIn('simctl ui "$UDID" increase_contrast enabled', ios)
        self.assertIn("com.apple.Accessibility ReduceMotionEnabled -bool true", ios)
        self.assertIn("settings put secure high_text_contrast_enabled 1", android)
        for script in (android, ios, web_run):
            self.assertIn("color filter $COLOR_FILTER", script)
        for plat in ("android", "ios", "web"):
            self.assertIn("COLOR_FILTER: ${{ matrix.color_filter }}", job(plat))
        # Before the app starts, so it reads them at launch
        self.assertLess(ios.index("increase_contrast"), ios.index("simctl launch"))
        self.assertLess(ios.index("ReduceMotionEnabled"), ios.index("simctl launch"))
        self.assertLess(android.index("high_text_contrast_enabled"), android.index("monkey -p"))
        # Web: browser context options, set before the page opens
        web = (ROOT / "scripts/web/browser.py").read_text(encoding="utf-8")
        self.assertIn('reduced_motion="reduce" if env.get("REDUCE_MOTION") == "true"', web)
        self.assertIn('contrast="more" if env.get("INCREASE_CONTRAST") == "true"', web)
        self.assertLess(web.index("reduced_motion="), web.index("new_page()"))

    def test_network_reaches_the_row_and_rejects_bad_values(self):
        with_net = [p for p in PERSONAS if p["device"].get("network")]
        self.assertTrue(with_net, "expected at least one persona with network")
        for p in with_net:
            row = rows(p["platform"], p["id"])[0]
            self.assertEqual(row["network"], p["device"]["network"])

        with tempfile.TemporaryDirectory() as tmp:
            pfile = Path(tmp) / "personas.json"
            samples = [
                {"id": f"a_{n}", "platform": "android", "device": {"network": n}}
                for n in NETWORK_CONDITIONS
            ] + [
                {"id": "a_default", "platform": "android", "device": {}},
                {"id": "a_empty", "platform": "android", "device": {"network": ""}},
                {"id": "a_bad", "platform": "android", "device": {"network": "offline"}},
                {"id": "a_int", "platform": "android", "device": {"network": 0}},
                {"id": "a_bool", "platform": "android", "device": {"network": True}},
                {"id": "i_slow", "platform": "ios", "device": {"network": "slow"}},
                {"id": "w_flaky", "platform": "web", "device": {"network": "flaky"}},
            ]
            pfile.write_text(json.dumps(samples), encoding="utf-8")
            for n in NETWORK_CONDITIONS:
                self.assertEqual(rows("android", f"a_{n}", cwd=tmp)[0]["network"], n)
            self.assertEqual(rows("android", "a_default", cwd=tmp)[0]["network"], "")
            self.assertEqual(rows("android", "a_empty", cwd=tmp)[0]["network"], "")
            for pid in ("a_bad", "a_int", "a_bool"):
                out = matrix("android", pid, cwd=tmp)
                self.assertNotEqual(out.returncode, 0)
                self.assertIn("Unknown network", out.stderr)
            for plat, pid in (("ios", "i_slow"), ("web", "w_flaky")):
                out = matrix(plat, pid, cwd=tmp)
                self.assertNotEqual(out.returncode, 0)
                self.assertIn("Android-only", out.stderr)

    def test_android_run_script_applies_network_condition(self):
        android = (ROOT / "scripts/android/run_agent.sh").read_text(encoding="utf-8")
        self.assertIn("NETWORK: ${{ matrix.network }}", job("android"))
        self.assertIn('adb emu network speed "$NET_SPEED"', android)
        self.assertIn('adb emu network delay "$NET_DELAY"', android)
        self.assertIn('slow)  NET_SPEED="edge"; NET_DELAY="edge"', android)
        self.assertIn('flaky) NET_SPEED="edge"; NET_DELAY="500:3000"', android)
        # The job log shows what the emulator applied
        self.assertIn("adb emu network status", android)
        # Applied after the APK is installed and before the app launches
        self.assertLess(android.index("adb install"), android.index("adb emu network speed"))
        self.assertLess(android.index("adb emu network delay"), android.index("monkey -p"))
        # Prompt says what the condition is for so normal loading time is not flagged as a bug
        self.assertIn("report spinners that never stop, double submits or errors with no message, not normal loading time", android)

    def test_rows_have_every_key_the_jobs_read(self):
        for platform in ("android", "ios", "web"):
            used = set(re.findall(r"matrix\.([a-z_]+)", job(platform)))
            for row in rows(platform, "all"):
                self.assertFalse(used - set(row), f"{platform} job reads {used - set(row)}, missing in {row}")


class Personas(unittest.TestCase):
    def test_ids_are_unique_and_simple(self):
        ids = [p["id"] for p in PERSONAS]
        self.assertEqual(len(ids), len(set(ids)))
        for pid in ids:
            self.assertRegex(pid, r"^[a-z][a-z0-9_-]*$")

    def test_each_persona_is_complete(self):
        for p in PERSONAS:
            with self.subTest(p["id"]):
                self.assertIn(p["platform"], ("android", "ios", "web"))
                for key in ("profile", "goal", "locale", "device"):
                    self.assertTrue(p.get(key), key)
                self.assertRegex(p["locale"], r"^[a-z]{2,3}(-[A-Za-z0-9]+)*$")
                lat, lon = p["geo"]
                self.assertTrue(-90 <= lat <= 90 and -180 <= lon <= 180)
                self.assertIn(p["device"]["theme"], ("light", "dark"))

    def test_devices_use_values_the_emulators_accept(self):
        for p in PERSONAS:
            d = p["device"]
            with self.subTest(p["id"]):
                for key in ("increase_contrast", "reduce_motion"):
                    if key in d:
                        self.assertIsInstance(d[key], bool, key)
                if p["platform"] == "android":
                    # Animations are off on every emulator already (disable-animations)
                    self.assertNotIn("reduce_motion", d)
                if "color_filter" in d:
                    self.assertIn(d["color_filter"], COLOR_FILTERS)
                if "network" in d:
                    self.assertEqual(p["platform"], "android")
                    self.assertIn(d["network"], NETWORK_CONDITIONS)
                if p["platform"] == "web":
                    # A Playwright device name (tests/test_web.py checks them when Playwright is installed)
                    self.assertTrue(d["emulate"] and d["name"])
                    self.assertNotIn("simulator", d)
                elif p["platform"] == "ios":
                    self.assertIn(d["text_size"], IOS_TEXT_SIZES)
                    self.assertTrue(d["simulator"].startswith(("iPhone", "iPad")))
                    self.assertIsInstance(d["ios"], int)
                else:
                    self.assertIn(d["android_api"], range(29, 37))
                    self.assertTrue(0.8 <= float(d["font_scale"]) <= 2.0)
                    self.assertTrue(d["profile"] and d["name"])


class Coverage(unittest.TestCase):
    """What the persona set must keep covering: one job per persona, so a gap here is a gap in a run."""

    def setUp(self):
        self.android = [p for p in PERSONAS if p["platform"] == "android"]
        self.ios = [p for p in PERSONAS if p["platform"] == "ios"]

    def test_every_persona_is_moroccan(self):
        for p in PERSONAS:
            with self.subTest(p["id"]):
                self.assertIn(p["locale"], LOCALES)
                lat, lon = p["geo"]
                self.assertTrue(MOROCCO["lat"][0] <= lat <= MOROCCO["lat"][1], f"{lat} is outside Morocco")
                self.assertTrue(MOROCCO["lon"][0] <= lon <= MOROCCO["lon"][1], f"{lon} is outside Morocco")

    def test_both_platforms_keep_a_full_set(self):
        self.assertGreaterEqual(len(self.android), 15)
        self.assertGreaterEqual(len(self.ios), 10)
        for group in (self.android, self.ios):
            self.assertEqual({p["device"]["theme"] for p in group}, {"light", "dark"})

    def test_the_four_languages_are_covered_on_both_platforms(self):
        for group, name in ((self.android, "android"), (self.ios, "ios")):
            locales = {p["locale"] for p in group}
            with self.subTest(name):
                self.assertIn("ar-MA", locales)
                self.assertIn("fr-MA", locales)
                self.assertTrue({l for l in locales if l.startswith("en")}, "no English persona")
        # Darija and Modern Standard Arabic both read ar-MA: only the profile says which
        profiles = " ".join(p["profile"] for p in PERSONAS)
        self.assertGreaterEqual(profiles.count("Darija"), 5)
        self.assertGreaterEqual(profiles.count("Modern Standard Arabic"), 5)

    def test_ages_and_jobs_are_spread(self):
        ages = []
        for p in PERSONAS:
            with self.subTest(p["id"]):
                found = re.search(r", (\d{2}),", p["profile"])
                self.assertTrue(found, f"no age in profile: {p['profile']!r}")
                ages.append(int(found.group(1)))
        self.assertLess(min(ages), 25, "no young persona")
        self.assertGreater(max(ages), 65, "no elderly persona")

    def test_android_devices_are_profiles_the_emulator_knows(self):
        for p in self.android:
            with self.subTest(p["id"]):
                self.assertIn(p["device"]["profile"], ANDROID_PROFILES)

    def test_ios_devices_are_models_the_simulator_knows(self):
        for p in self.ios:
            with self.subTest(p["id"]):
                self.assertIn(p["device"]["simulator"], IOS_MODELS)

    def test_android_covers_every_api_level_and_the_font_range(self):
        self.assertEqual({p["device"]["android_api"] for p in self.android}, set(range(29, 37)))
        fonts = {float(p["device"]["font_scale"]) for p in self.android}
        self.assertEqual(min(fonts), 0.8)
        self.assertEqual(max(fonts), 2.0)
        self.assertGreaterEqual(len(fonts), 6)

    def test_ios_covers_every_text_size(self):
        self.assertEqual({p["device"]["text_size"] for p in self.ios}, IOS_TEXT_SIZES)

    def test_small_phones_and_tablets_are_both_in_the_set(self):
        profiles = {p["device"]["profile"] for p in self.android}
        self.assertTrue(profiles & ANDROID_SMALL, "no small Android phone")
        self.assertTrue(profiles & ANDROID_TABLETS, "no Android tablet")
        models = {p["device"]["simulator"] for p in self.ios}
        self.assertTrue({m for m in models if m.startswith("iPad")}, "no iPad")
        self.assertTrue({m for m in models if "SE" in m or "mini" in m}, "no small iPhone")

    def test_every_accessibility_and_network_condition_is_used(self):
        for f in COLOR_FILTERS:
            self.assertTrue([p for p in PERSONAS if p["device"].get("color_filter") == f], f)
        for group, name in ((self.android, "android"), (self.ios, "ios")):
            with self.subTest(name):
                self.assertTrue([p for p in group if p["device"].get("color_filter")], "no color filter")
                self.assertTrue([p for p in group if p["device"].get("increase_contrast")], "no increased contrast")
        for n in NETWORK_CONDITIONS:
            self.assertTrue([p for p in self.android if p["device"].get("network") == n], n)
        self.assertTrue([p for p in self.ios if p["device"].get("reduce_motion")], "no reduced motion")

    def test_each_persona_is_a_distinct_setup(self):
        setups = [(p["platform"], p["locale"], json.dumps(p["device"], sort_keys=True)) for p in PERSONAS]
        duplicates = [s for s, n in collections.Counter(setups).items() if n > 1]
        self.assertEqual(duplicates, [], "two personas would run the exact same job")

    def test_each_persona_says_what_to_check(self):
        for p in PERSONAS:
            with self.subTest(p["id"]):
                self.assertGreater(len(p["goal"]), 40, "goal too vague to drive an agent")
                self.assertGreater(len(p["profile"]), 40, "profile too thin to play")


class Docs(unittest.TestCase):
    """Every persona a document or a kept trace names must still exist, on the platform it is given to."""

    PLATFORM_OF = {"android_personas": "android", "ios_personas": "ios", "web_personas": "web"}

    def files(self):
        for pattern in ("*.md", "docs/*.md", "i18n/*/*.md", "i18n/*/docs/*.md"):
            for f in ROOT.glob(pattern):
                if f.parts[-2:-1] != ("runs",):   # docs/runs/: records of past runs, with their personas
                    yield f
        yield ROOT / ".gitlab-ci.yml"

    def test_persona_ids_in_the_docs_exist(self):
        known = {p["id"]: p["platform"] for p in PERSONAS}
        for f in self.files():
            text = f.read_text(encoding="utf-8")
            for key, platform in self.PLATFORM_OF.items():
                for group in re.findall(rf"{key}[=:] ?([a-z0-9_,\-]+)", text):
                    for pid in group.split(","):
                        if pid in ("all", "none", ""):
                            continue
                        with self.subTest(f"{f.relative_to(ROOT)}: {key}={pid}"):
                            self.assertEqual(known.get(pid), platform, "unknown persona in a command")
            for pid in re.findall(r"^\s*PERSONA: ([a-z0-9_-]+)", text, re.M):
                with self.subTest(f"{f.relative_to(ROOT)}: PERSONA={pid}"):
                    self.assertIn(pid, known)

    def test_kept_traces_sit_in_a_persona_folder(self):
        # scripts/replay_set.py reads traces/<app>/<persona>/*.trace.json
        known = {p["id"] for p in PERSONAS}
        for folder in sorted((ROOT / "traces").glob("*/*")):
            if folder.is_dir():
                with self.subTest(str(folder.relative_to(ROOT))):
                    self.assertIn(folder.name, known)


if __name__ == "__main__":
    unittest.main()
