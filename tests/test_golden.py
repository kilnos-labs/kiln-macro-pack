#!/usr/bin/env python3
"""The AD5X does what it did with 1.4.0 (tests/golden.py,
tests/fixtures/golden-1.4.json):

- every macro call of the record, on the same printer states, sends the
  same lines and remote calls, or stops with the same error: as an older
  Kiln OS reports it (printer.ad5x_plugins only), and as Kiln OS 1.3 does
  on the AD5X (plugin API 1.22: the same status also as
  printer.kiln_plugins, with the 1.22 keys, device.ad5x true, and plugins
  declared for another printer, which the AD5X runs as before); the one
  change there is 1.5.0's (owner 2026-12-11): a catalog plugin declared
  for other printers only is not offered on the AD5X either
  (creator5_only_hidden);
- KILN_PURGE's end is 1.6.1's (purge_drops_the_strand): the strand cools
  over the box before the pull; nothing else in it changed;
- the groups merged into Fluidd's and Mainsail's settings are the same
  (apart from the buttons added since, ADDED, each checked to sit right
  after the button it follows) with no kiln_os info and with the info of each AD5X image the pack runs
  on (tests/fixtures/kiln-os-info-ad5x.json): no button is left out there.

usage: python3 tests/test_golden.py
"""
import copy
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import golden as G  # noqa: E402

REC = G.load()
with open(os.path.join(HERE, "fixtures", "kiln-os-info-ad5x.json")) as f:
    INFO = {k: v for k, v in json.load(f).items() if not k.startswith("_")}
AD5X_DEVICE = {"id": "ad5x", "ad5x": True,
               "compatible": ["flashforge,ad5x", "ingenic,x2600"]}


def api122(p):
    """P as Kiln OS 1.3 (plugin API 1.22) reports it on the AD5X: the 1.22
    keys added (the plugin API number is left, the menu shows it), and the
    status under both names. Two plugins say they are for the Creator 5
    only: on the AD5X that changes nothing (Kiln runs them, the menu
    doesn't sort by it), except Install more: the catalog's Creator-5-only
    timelapse is not offered (creator5_only_hidden)."""
    st = p.get("ad5x_plugins")
    if not isinstance(st, dict):
        return p
    sort = {"group": "fits", "missing": [], "missing_choices": [],
            "reason": "", "pending": [], "uses_missing": []}
    for i in st.get("available", {}).values():
        i.update(copy.deepcopy(sort), devices=None, legacy=True,
                 declared=False, confirm="", confirmed=False, blocked="",
                 parts={})
    for e in st.get("catalog", {}).values():
        e.update(copy.deepcopy(sort), devices=None, hardware=None,
                 parts=None, declared=False, legacy=True)
    other = {"devices": ["flashforge,creator5"], "group": "other",
             "reason": "device", "declared": True, "legacy": False}
    if "spare" in st.get("available", {}):
        st["available"]["spare"].update(copy.deepcopy(other))
    if "timelapse" in st.get("catalog", {}):
        st["catalog"]["timelapse"].update(copy.deepcopy(other))
    st["device"] = dict(AD5X_DEVICE)
    p["kiln_plugins"] = st
    return p


TIMELAPSE_LINES = [
    'RESPOND TYPE=command MSG="action:prompt_text Timelapse: Videos / '
    'from the camera"',
    'RESPOND TYPE=command MSG="action:prompt_button Install|KILN_PLUGINS '
    'ACTION=install PLUGIN=timelapse|primary"']
OTHER_PRINTERS = ('RESPOND TYPE=command MSG="action:prompt_text 1 more are '
                  'for other printers."')
BACK = 'RESPOND TYPE=command MSG="action:prompt_footer_button Back|' \
       'KILN_PLUGINS|secondary"'
TIMELAPSE_REFUSED = {"error": "KILN_PLUGINS: timelapse is not for this "
                              "printer: Made for the Creator 5."}


def creator5_only_hidden(record):
    """The 1.4.0 record as 1.5.0 answers on Kiln OS 1.3 on the AD5X, with
    api122's timelapse made for the Creator 5 only (owner 2026-12-11: a
    catalog plugin whose devices don't name this printer is not offered):
    - PAGE=install: no "Timelapse: ..." line and no Install button for it
      (while printing only the line, there is no button then); "1 more are
      for other printers." before the Back button;
    - ACTION=install PLUGIN=timelapse, with or without CONFIRM=1, where
      1.4.0 asked or sent INSTALL_PLUGIN: refused with "not for this
      printer: Made for the Creator 5.".
    Nothing else changes; the count of changed calls is checked."""
    out = copy.deepcopy(record)
    changed = 0
    for r in out:
        if r[1] != "KILN_PLUGINS" or "lines" not in r[4]:
            continue
        if r[2] == {"PAGE": "install"}:
            lines = [l for l in r[4]["lines"] if l not in TIMELAPSE_LINES]
            assert len(lines) < len(r[4]["lines"]), r
            lines.insert(lines.index(BACK), OTHER_PRINTERS)
            r[4]["lines"] = lines
            changed += 1
        elif r[2].get("ACTION") == "install" and \
                r[2].get("PLUGIN") == "timelapse":
            r[4] = dict(TIMELAPSE_REFUSED)
            changed += 1
    # PAGE=install on 5 printer states (plugins_none has no catalog),
    # ACTION=install with and without CONFIRM=1 on the 4 idle ones
    assert changed == 13, changed
    return out


SAVE_PURGE = "SAVE_GCODE_STATE NAME=kiln_macro_pack_purge"
OLD_PURGE_END = ["G1 E-1 F1800",
                 "RESTORE_GCODE_STATE NAME=kiln_macro_pack_purge MOVE=0",
                 "M106 S125", "G4 P2000", "_PURGE_WIPE", "M106 S0",
                 "G1 Y229.0 F3000"]


def purge_drops_the_strand(record, printers):
    """The record with 1.6.1's end of KILN_PURGE in place of 1.4.0's: the
    fan and the wait before the pull, 3 mm pulled, 2 put back in the box;
    and its start: the G-code state saved before the first move.
    The wait is 7 s when the loaded slot holds PETG, else 5 s."""
    out = copy.deepcopy(record)
    changed = 0
    for r in out:
        if r[1] != "KILN_PURGE" or "lines" not in r[4]:
            continue
        lines, p = r[4]["lines"], printers[r[3]]
        i = lines.index(OLD_PURGE_END[0])
        y = lines[i + 6]
        assert lines[i:i + 6] == OLD_PURGE_END[:6] and y[:4] == "G1 Y", r
        # saved before the first move; speed and flow at 100 %
        assert lines[i - 3:i - 1] == [SAVE_PURGE, "M83"], r
        del lines[i - 3]
        j = lines.index("_KILN_MACRO_PACK_LIFT Z=5")
        lines[j:j] = [SAVE_PURGE, "M220 S100", "M221 S100"]
        i += 2
        slot = str(p.get("ifs", {}).get("channel", 0))
        petg = "ifs" in p and p.get("ifs_materials", {}).get(
            "slots", {}).get(slot, {}).get("type") == "PETG"
        lines[i:i + 7] = [
            "M400", "M106 S125", "G4 P%d" % (7000 if petg else 5000),
            "G1 E-3 F300", "G4 P1000", "_PURGE_WIPE", "M106 S0", y,
            "G1 E2 F300",
            "RESTORE_GCODE_STATE NAME=kiln_macro_pack_purge MOVE=0"]
        changed += 1
    assert changed == 84, changed
    return out


def first_difference(got, want):
    """The first call that answers otherwise, as text, or None"""
    if len(got) != len(want):
        return "%d calls, the record has %d" % (len(got), len(want))
    for g, w in zip(got, want):
        if g != w:
            return "%s %s %s on %s:\n  now   %s\n  1.4.0 %s" % (
                w[0], w[1], json.dumps(w[2]), w[3],
                json.dumps(g[4])[:900], json.dumps(w[4])[:900])
    return None


def roundtrip(x):
    return json.loads(json.dumps(x))


class Macros(unittest.TestCase):
    def test_record_is_whole(self):
        self.assertEqual(len(REC["macros"]), len(G.all_cases()))
        self.assertGreater(sum("lines" in r[4] for r in REC["macros"]), 600)

    def test_older_kiln_os(self):
        got = roundtrip(G.macros_record(REC["printers"]))
        self.assertIsNone(first_difference(got, purge_drops_the_strand(
            REC["macros"], REC["printers"])))

    def test_kiln_os_1_3_on_the_ad5x(self):
        got = roundtrip(G.macros_record(REC["printers"], transform=api122))
        self.assertIsNone(first_difference(
            got, creator5_only_hidden(purge_drops_the_strand(
                REC["macros"], REC["printers"]))))

    def test_1_22_status_is_kilns(self):
        """api122's keys are the ones Kiln OS's plugin manager reports
        (with a Kiln OS checkout: KILN_OS or KILN_TOOLS)"""
        kiln = os.environ.get("KILN_OS") or (
            os.environ.get("KILN_TOOLS") and os.path.dirname(
                os.path.abspath(os.environ["KILN_TOOLS"])))
        if not kiln:
            self.skipTest("no Kiln OS checkout")
        with open(G.kmp.plugin_manager(kiln)) as f:
            src = f.read()
        if "def _printer_keys" not in src:
            self.skipTest("Kiln OS checkout older than plugin API 1.22")
        for key in ("'group'", "'missing'", "'missing_choices'",
                    "'reason'", "'pending'", "'uses_missing'",
                    "confirm=info['confirm']", "confirmed=info['confirmed']",
                    "blocked=info['blocked']", "legacy=", "declared=",
                    "'device': {'id'", "'ad5x': self.device['ad5x']"):
            self.assertIn(key, src)
        self.assertIn('add_object("kiln_plugins", obj)', src)


# Buttons added to ui-groups.json after 1.4.0, with the release and the
# macro they follow: on the AD5X they are new buttons, everything else in
# the groups stays as 1.4.0 merged it (Groups compares without them)
ADDED = {"KILN_NOZZLE_GUARD_SETUP": ("1.6.0", "KILN_NOZZLE_GUARD"),
         "KILN_BED_MESH": ("1.6.1", "SETUP_WIZARD")}


def without_added(spec):
    spec = copy.deepcopy(spec)
    for g in spec["groups"]:
        g["macros"] = [m for m in g["macros"] if m["macro"] not in ADDED]
    return spec


class Groups(unittest.TestCase):
    def setUp(self):
        self.mod = G.component_module()
        self.spec = without_added(self.mod.load_spec())

    def test_added_buttons(self):
        """Each added button is in ui-groups.json, in the group of the
        macro it follows, right after it"""
        for g in self.mod.load_spec()["groups"]:
            names = [m["macro"] for m in g["macros"]]
            for i, n in enumerate(names):
                if n in ADDED:
                    self.assertGreater(i, 0, n)
                    self.assertEqual(names[i - 1], ADDED[n][1], n)
        listed = [m["macro"] for g in self.mod.load_spec()["groups"]
                  for m in g["macros"]]
        for n in ADDED:
            self.assertIn(n, listed)

    def check(self, spec):
        got = roundtrip(G.ui_record(self.mod, REC["ui_starts"], spec))
        for k in REC["ui"]:
            self.assertEqual(got[k], REC["ui"][k], k)
        self.assertEqual(sorted(got), sorted(REC["ui"]))

    def test_no_info(self):
        self.check(self.spec)
        spec, left = self.mod.filter_spec(self.spec, None)
        self.assertEqual(left, {"hidden": [], "waiting": []})
        self.check(spec)

    def test_ad5x_images(self):
        self.assertEqual(sorted(INFO), ["1.0.1", "1.2", "1.20", "1.22",
                                        "1.22-512"])
        for name, info in INFO.items():
            with self.subTest(image=name):
                spec, left = self.mod.filter_spec(self.spec, info)
                self.assertEqual(left, {"hidden": [], "waiting": []})
                self.check(spec)

    def test_ad5x_info_is_kilns(self):
        """The 1.22 fixture's device features are what Kiln OS's AD5X
        device.toml makes (with a Kiln OS checkout of plugin API 1.22)"""
        kiln = os.environ.get("KILN_OS") or (
            os.environ.get("KILN_TOOLS") and os.path.dirname(
                os.path.abspath(os.environ["KILN_TOOLS"])))
        if not kiln:
            self.skipTest("no Kiln OS checkout")
        tool = os.path.join(kiln, "buildroot/board/common/kiln_device.py")
        toml = os.path.join(kiln, "buildroot/board/ad5x/device.toml")
        if not (os.path.isfile(tool) and os.path.isfile(toml)):
            self.skipTest("Kiln OS checkout without device.toml")
        import subprocess
        out = subprocess.run([sys.executable, "-I", tool, "json", toml],
                             capture_output=True, text=True, check=True)
        dev = json.loads(out.stdout)
        if "compatible" not in dev:
            self.skipTest("Kiln OS checkout older than plugin API 1.22")
        self.assertEqual(INFO["1.22"]["device"]["features"], dev["features"])
        self.assertEqual(INFO["1.22"]["device"]["compatible"],
                         dev["compatible"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
