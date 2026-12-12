"""Guards for the data the LLM and the engine actually read.

Every failure encoded here was a real bug that shipped silently and was found
by hand weeks or months later: an ability extracted as dealing nothing, prose
written into a numeric field, a derived file left stale after its source
changed. None of it broke a page or raised an exception -- the site rendered,
the engine scored, the build generated, and the number was simply wrong.

So these are not unit tests of functions. They assert properties of the data
files, which is where this project's defects actually live.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import scripts.audit_formulas as audit

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
WEB = ROOT / "web-next" / "src" / "data"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def formulas() -> dict:
    return load(DATA / "ability_formulas.json")


@pytest.fixture(scope="module")
def champions() -> list[dict]:
    return load(DATA / "champions_wr.json")


def records(formulas: dict) -> dict:
    return {k: v for k, v in formulas.items() if not k.startswith("_")}


def numbers_in(value) -> list[float]:
    """Every number a formula field asserts, whatever shape it is stored in."""
    if isinstance(value, dict):
        value = value.get("lvlRange") or []
    if not isinstance(value, list):
        value = [value]
    return [v for v in value if isinstance(v, (int, float))]


# --------------------------------------------------------------------------
# the audit, as a test
# --------------------------------------------------------------------------

class TestAbilityExtraction:
    def test_no_ability_that_states_damage_is_extracted_as_empty(self):
        """The failure that hid Heimerdinger's W dealing zero for months."""
        hard = audit.collect()["hard"]
        assert hard == [], (
            "abilities whose tooltip states damage they deal, extracted with no damage "
            f"component: {[(c, s, n) for c, s, n, _ in hard]}"
        )

    def test_known_gaps_are_all_still_genuinely_empty(self):
        """A gap that got fixed must leave the list, or it hides a regression."""
        stale = audit.collect()["staleKnownGaps"]
        assert stale == [], f"no longer empty, drop from KNOWN_GAPS: {stale}"

    def test_grounding_rejects_nothing_new(self):
        """Rejections are listed rather than counted so a NEW one fails here.

        Fix the entry or add it deliberately; do not raise a threshold.
        """
        # Warwick 4 joined with the 2026-08-07 re-extraction (patch 7.2 gaps):
        # the model proposed an Eternal Hunger on-hit during Infinite Duress
        # with a per-level base (46.0) that the tooltip never prints, and the
        # grounding filter rightly dropped that component while keeping the
        # rest of the ultimate.
        known = {("Pyke", "4"), ("Warwick", "4")}
        found = {(c, s) for c, s, _, _ in audit.collect()["ungrounded"]}
        assert found <= known, f"new grounding rejections: {sorted(found - known)}"


class TestFormulaShape:
    def test_every_champion_and_form_has_formulas(self, formulas, champions):
        expected = {c["name"] for c in champions}
        expected |= {f["name"] for c in champions for f in (c.get("forms") or [])}
        assert expected <= set(records(formulas)), (
            f"missing formulas: {sorted(expected - set(records(formulas)))}")

    def test_numeric_fields_hold_numbers(self, formulas):
        """Sett's shield once had base "grit consumed", which reached the
        exported JSON and broke the typed frontend."""
        bad = []
        for name, rec in records(formulas).items():
            for slot, ability in (rec.get("abilities") or {}).items():
                for key in ("damage", "defensive", "steroids"):
                    for part in ability.get(key) or []:
                        if not isinstance(part, dict):
                            bad.append(f"{name}[{slot}] {key}: {part!r:.40}")
                            continue
                        for field in ("base", "flat", "pct", "hits"):
                            raw = part.get(field)
                            if raw is None:
                                continue
                            flat = raw.get("lvlRange") if isinstance(raw, dict) else raw
                            values = flat if isinstance(flat, list) else [flat]
                            if any(not isinstance(v, (int, float)) for v in values):
                                bad.append(f"{name}[{slot}] {key}.{field}={raw!r:.40}")
        assert bad == [], f"non-numeric values in numeric fields: {bad}"

    def test_no_released_champion_simulates_to_zero_damage(self, formulas):
        """Components can exist and still compute to nothing, which no other
        check sees. Cho'Gath is exempt: he is unreleased and his tooltips are
        placeholders with no numbers at all."""
        unreleased = {"Cho'Gath"}
        dead = []
        for name, rec in records(formulas).items():
            if name in unreleased:
                continue
            live = False
            for ability in (rec.get("abilities") or {}).values():
                for part in ability.get("damage") or []:
                    if not isinstance(part, dict):
                        continue
                    if any(v for v in numbers_in(part.get("base"))):
                        live = True
                    if any(any(v for v in numbers_in(r.get("pct")))
                           for r in part.get("ratios") or []):
                        live = True
            if not live:
                dead.append(name)
        assert dead == [], f"champions whose whole kit computes to zero damage: {dead}"


class TestCuratedFilesMatchTheRoster:
    def test_build_presets_do_not_reference_retired_items_or_runes(self):
        catalog = load(DATA / "items.json") + load(DATA / "runes.json")
        retired = {
            entry[field].casefold()
            for entry in catalog if entry.get("removedIn")
            for field in ("name", "slug")
        }
        presets = (DATA / "champion_builds.json").read_text(encoding="utf-8").casefold()
        stale = sorted(entry for entry in retired if entry in presets)
        assert not stale, f"Curated build presets still reference retired gear: {stale}"

    def test_heal_targets_point_at_real_abilities(self, formulas):
        targets = load(DATA / "heal_targets.json")["champions"]
        recs = records(formulas)
        missing = [f"{champ}[{slot}]"
                   for champ, slots in targets.items()
                   for slot in slots
                   if champ not in recs or slot not in (recs[champ].get("abilities") or {})]
        assert missing == [], f"heal_targets references abilities that do not exist: {missing}"

    def test_aoe_ult_list_names_real_champions(self, champions):
        names = {c["name"] for c in champions}
        listed = set(load(DATA / "ult_shape.json")["aoeUlts"])
        assert listed <= names, f"ult_shape names unknown champions: {sorted(listed - names)}"

    def test_kit_amps_point_at_real_champions(self):
        from web.ability_data import load_ability_formulas

        amps = load(DATA / "kit_amps.json")["champions"]
        unknown = set(amps) - set(load_ability_formulas())
        assert not unknown, f"kit_amps names unknown champion kits: {sorted(unknown)}"


# --------------------------------------------------------------------------
# derived files: stale data renders fine and is simply wrong
# --------------------------------------------------------------------------

class TestDerivedDataIsFresh:
    def test_frontend_builds_match_the_source(self):
        """builds.json is a copy of champion_builds.json. It has drifted before,
        leaving the site serving builds the source no longer had."""
        assert load(WEB / "builds.json") == load(DATA / "champion_builds.json"), (
            "web-next/src/data/builds.json is stale; it is written from "
            "data/champion_builds.json by scripts/build_champions_llm.py")

    def test_engine_formulas_match_the_source(self):
        """engine.json must equal what the exporter builds from the sources.

        It is no longer a verbatim copy of ability_formulas.json: combos come
        from champion_combos.json and recovered durations and every-N counts
        from ability_conditions.json, both applied at export. Rather than
        listing the fields that may differ -- which needs editing every time an
        overlay is added, and silently stops checking whatever is forgotten --
        this applies the SAME overlays the exporter does and compares the whole
        thing.
        """
        from web.ability_data import load_ability_formulas

        expected = load_ability_formulas()

        assert load(WEB / "engine.json")["formulas"] == expected, (
            "engine.json is stale; re-run python -m scripts.export_engine_data")

    def test_no_ability_scores_zero_because_every_component_is_alt(self):
        """An ability whose damage components are ALL flagged `alt` is invisible.

        Both engines filter on `!alt` to stop a base-plus-variant pair being
        counted twice. That is right when there is a base to keep; when every
        component is a variant it deletes the ability outright, silently. Ten
        abilities were in that state at once, including Jhin's passive, Jinx's
        rocket launcher, Jax's W and Riven's ultimate, and nothing anywhere
        said so. Each is now revived through data/auto_replacement.json, which
        picks exactly ONE component per ability.

        This guards the class rather than those ten: a re-extraction that
        produces a new all-alt ability fails here instead of quietly costing a
        champion an ability's worth of damage.
        """
        formulas = load(WEB / "engine.json")["formulas"]
        dead = [
            f"{name}[{slot}] {ability.get('name')}"
            for name, record in formulas.items()
            for slot, ability in (record.get("abilities") or {}).items()
            if (ability.get("damage") or [])
            and all(c.get("alt") for c in ability["damage"])
        ]
        assert not dead, (
            "these abilities contribute no damage because every component is "
            "flagged alt; revive exactly one of each in "
            f"data/auto_replacement.json: {dead}"
        )

    def test_owner_verified_cooldowns_reach_the_engine(self):
        """A cooldown read off the game must be what the engine ships.

        The scrape gave Kayn's two forms DIFFERENT cooldowns and both sets were
        wrong; the game gives base, Shadow Assassin and Rhaast the same ones.
        This checks the overlay is applied rather than merely present.
        """
        overlay = load(DATA / "ability_cooldown_corrections.json")["champions"]
        shipped = load(WEB / "engine.json")["formulas"]
        for name, entry in overlay.items():
            for slot, fix in (entry.get("abilities") or {}).items():
                got = shipped[name]["abilities"][slot]["cooldowns"]
                assert got == [float(v) for v in fix["cooldowns"]], f"{name} slot {slot}"

    def test_the_kayn_forms_agree_where_they_should_and_differ_where_they_do(self):
        """This test previously asserted the forms were IDENTICAL, which was my
        assumption rather than a checked fact -- the owner then read the game
        and found Shadow Assassin has a shorter Blade's Reach and a much
        shorter Shadow Step. Q and the ultimate really are shared.

        Kept as a test because the shape still catches the original bug: the
        scrape had every one of these wrong, in both directions.
        """
        shipped = load(WEB / "engine.json")["formulas"]
        base = shipped["Kayn"]["abilities"]
        blue = shipped["Kayn (Shadow Assassin)"]["abilities"]
        red = shipped["Kayn (Rhaast)"]["abilities"]
        for slot in ("1", "4"):
            assert blue[slot]["cooldowns"] == red[slot]["cooldowns"], slot
        # Shadow Step is the form's identity: 7s flat versus 18/16/14/12.
        assert blue["3"]["cooldowns"] == [7.0, 7.0, 7.0, 7.0]
        assert red["3"]["cooldowns"] == [18.0, 16.0, 14.0, 12.0]
        assert blue["2"]["cooldowns"] == [11.0, 10.0, 9.0, 8.0]
        assert red["2"]["cooldowns"] == [12.0, 11.0, 10.0, 9.0]
        assert base["2"]["cooldowns"] == red["2"]["cooldowns"]
        assert base["3"]["cooldowns"] == red["3"]["cooldowns"]

    def test_recovered_conditions_reach_the_engine(self):
        """A duration recovered into the overlay must be in the exported data.

        Without this the recovery silently does nothing: the engines read
        durationS, and an overlay that never lands leaves every buff permanent
        again -- the exact bug it was written to fix.
        """
        overlay = load(DATA / "ability_conditions.json")
        engine = load(WEB / "engine.json")["formulas"]
        missing = []
        for name, entries in (overlay.get("durations") or {}).items():
            for key, value in entries.items():
                slot, _, idx = key.partition(":")
                steroids = ((engine.get(name, {}).get("abilities") or {})
                            .get(slot, {}).get("steroids") or [])
                if not idx.isdigit() or int(idx) >= len(steroids):
                    continue
                if steroids[int(idx)].get("durationS") != value["seconds"]:
                    missing.append(f"{name}[{key}]")
        assert missing == [], (
            f"recovered durations did not reach engine.json: {missing[:5]}; "
            "re-run python -m scripts.export_engine_data")

    def test_roster_holds_champions_and_engine_holds_forms(self, champions):
        """A transform form is a kit, not a champion: the engine needs it so it
        can simulate the transformed state, the roster must not have it or the
        form appears in every champion list and enemy picker."""
        roster = load(WEB / "roster.json")
        engine = load(WEB / "engine.json")["champions"]
        forms = {f["name"] for c in champions for f in (c.get("forms") or [])}
        assert forms, "expected at least one transform form in the scrape"
        assert not (forms & set(roster)), f"forms leaked into the roster: {sorted(forms & set(roster))}"
        assert forms <= set(engine), f"forms missing from the engine: {sorted(forms - set(engine))}"

    def test_champion_details_covers_every_champion_and_form(self, champions):
        details = load(WEB / "champion_details.json")
        expected = {c["slug"] for c in champions}
        expected |= {f["slug"] for c in champions for f in (c.get("forms") or [])}
        assert expected <= set(details), (
            "champion_details.json is stale; re-run python -m scripts.export_champion_details. "
            f"missing: {sorted(expected - set(details))}")

    def test_public_ability_cards_and_engines_use_the_same_resolved_kit(self, champions):
        from scripts.audit_ability_alignment import check_alignment
        from web import fight_engine

        issues = check_alignment(fight_engine.FORMULAS, load(WEB / "engine.json"),
                                 load(WEB / "champion_details.json"), champions)
        assert not issues, "\n".join(issues)

    def test_alignment_detects_an_armor_penetration_rule_missing_from_both_engines(self, champions):
        from scripts.audit_ability_alignment import check_alignment

        engine = load(WEB / "engine.json")
        formulas = engine["formulas"]
        formulas["Pantheon"]["abilities"]["4"]["steroids"] = []

        issues = check_alignment(formulas, engine, load(WEB / "champion_details.json"), champions)
        assert "Pantheon R passive armor penetration differs from the ability card" in issues


class TestKaynBaseStats:
    """Owner-read level 1 and level 15, growing linearly between them.

    The scrape had almost every number wrong: hp 630 where it is 725, armor 40
    where it is 44, mr 36 where it is 38, attack speed 0.80 where it is 0.85,
    level-15 AD understated by 14 -- and no mana, mana regen or ability haste
    at all on a champion who uses mana.
    """

    # Attack speed is the one line here that does NOT come from the owner's
    # reading any more. Patch 7.3 restated attack speed for the whole roster
    # and published the numbers (ratio 0.67, base bonus 0.2, 0.018 per level),
    # which puts Kayn at 0.804 rather than the 0.80 read in 7.2 and 0.973 at
    # level 15 rather than 1.01. The published table is the newer authority;
    # every other number is still the in-game reading.
    L1 = {"ad": 70, "hp": 630, "mana": 420, "armor": 40, "mr": 36,
          "attackSpeed": 0.804, "hpRegen": 8, "manaRegen": 12, "moveSpeed": 350,
          "tenacity": 3}
    L15 = {"ad": 126, "hp": 2422, "mana": 1260, "armor": 110, "mr": 64,
           "attackSpeed": 0.9728, "hpRegen": 20, "manaRegen": 26, "moveSpeed": 350,
           "tenacity": 3}

    def _stats(self, name):
        return load(WEB / "engine.json")["champions"][name]["baseStats"]

    def test_level_one_matches_the_game(self):
        for form in ("Kayn", "Kayn (Rhaast)"):
            got = self._stats(form)
            for stat, want in self.L1.items():
                assert got[stat]["base"] == want, f"{form} {stat}"

    def test_level_fifteen_matches_the_game(self):
        for form in ("Kayn", "Kayn (Rhaast)"):
            got = self._stats(form)
            for stat, want in self.L15.items():
                assert got[stat]["lvl15"] == want, f"{form} {stat}"

    def test_the_growth_actually_reaches_level_fifteen(self):
        """perLevel is not decoration: base + 14 growths must land on lvl15, or
        every level between 1 and 15 is wrong while both ends look right."""
        for form in ("Kayn", "Kayn (Rhaast)"):
            for stat, entry in self._stats(form).items():
                if "perLevel" not in entry or "lvl15" not in entry:
                    continue
                reached = entry["base"] + entry["perLevel"] * 14
                assert abs(reached - entry["lvl15"]) < 0.01, f"{form} {stat}: {reached}"

    def test_both_forms_share_a_body(self):
        """The transform changes the abilities, not the base stats."""
        assert self._stats("Kayn") == self._stats("Kayn (Rhaast)")

    def test_he_carries_no_base_ability_haste(self):
        """Verified as genuinely 0 at every level, so no entry is carried.

        An earlier pass here asserted 5 growing to 10, from a stat sheet the
        owner later corrected. Kept as a test because "we checked and it is
        zero" is worth recording -- otherwise the next person adds it back.
        """
        for form in ("Kayn", "Kayn (Rhaast)"):
            assert "abilityHaste" not in self._stats(form), form

    def test_innate_tenacity_is_carried(self):
        """3% at every level. listedBuildStats had tenacity hard-coded to 0, so
        a champion with innate tenacity showed none until an item granted it."""
        for form in ("Kayn", "Kayn (Rhaast)"):
            assert self._stats(form)["tenacity"]["base"] == 3, form

    def test_he_has_a_mana_pool_at_all(self):
        """The specific omission: a mana champion carrying no mana meant every
        mana-scaling judgement about him was made against zero."""
        for form in ("Kayn", "Kayn (Rhaast)"):
            assert self._stats(form)["mana"]["base"] > 0, form
