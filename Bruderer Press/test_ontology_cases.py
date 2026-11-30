import tempfile
from pathlib import Path

import owlready2
from owlready2 import World, destroy_entity, sync_reasoner_hermit

import config as C
from build_ontology import RELATIONS, build, close_world
from step5_reason import diagnose

ALL = list(RELATIONS)


def pattern(violated=(), borderline=()) -> dict:
    return {r: "Violated" if r in violated else "Borderline" if r in borderline else "Satisfied" for r in ALL}


CASES = [
    ("Kistler-Offset (S2, T1 spät)", pattern(["Z1", "Z7_FE_DAQ"]), "SensorFault(PunchForceSensor)"),
    ("Presse-Offset (S3)", pattern(["Z1", "Z5_PressForce", "Z7_FE_Machine"]), "SensorFault(PressForce)"),
    ("Presse-Gain (S4)", pattern(["Z1", "Z7_FE_Machine"]), "SensorFault(PressForce)"),
    ("Kraftänderung (P1, W1)", pattern(["Z7_FE_DAQ", "Z7_FE_Machine"]), "ProcessFault(P_ForceChange)"),
    ("Nur Redundanz (U1)", pattern(["Z1"]), "Undecidable{S_PressForce, S_PunchForceSensor}"),
    ("T1 mitte", pattern(["Z1"], ["Z7_FE_DAQ"]), "Undecidable{S_PressForce, S_PunchForceSensor}"),
    ("W1 Übergang", pattern(["Z7_FE_Machine"], ["Z7_FE_DAQ"]), "Undecidable{P_ForceChange, S_PressForce}"),
    ("Nur Kistler-Band", pattern(["Z7_FE_DAQ"]), "SensorFault(PunchForceSensor)"),
    ("Beide Kraftketten (U2)", pattern(["Z1", "Z5_PressForce", "Z7_FE_DAQ", "Z7_FE_Machine"]), "UnknownCause"),
    ("Pyrometer-Gain (S6)", pattern(["Z2", "Z7_TZ_Optical"]), "SensorFault(Pyrometer)"),
    ("Thermoelement-Offset", pattern(["Z2", "Z7_TZ_Contact"]), "SensorFault(ThermoElement)"),
    ("Temperaturänderung (P2)", pattern(["Z7_TZ_Contact", "Z7_TZ_Optical"]), "ProcessFault(P_TempChange)"),
    ("Kraft und Temperatur zugleich", pattern(["Z7_FE_Machine", "Z7_TZ_Optical"]), "UnknownCause"),
    ("Alles erfüllt", pattern(), "NoFinding"),
]


def _modified_kb(modify) -> Path:
    if C.JAVA_EXE:
        owlready2.JAVA_EXE = C.JAVA_EXE
    w = World()
    onto = w.get_ontology(C.ONTOLOGY_FILE.as_uri()).load()
    with onto:
        modify(onto)
    close_world(onto, w)
    path = Path(tempfile.mkdtemp()) / "kb_modified.owl"
    onto.save(file=str(path), format="rdfxml")
    return path


def test_cases():
    for name, pat, expected in CASES:
        got = diagnose(pat)["finding"]
        assert got == expected, f"{name}: erwartet {expected}, erhalten {got}"


def test_removal_changes_diagnosis():
    pat = pattern(["Z7_FE_DAQ", "Z7_FE_Machine"])
    before = diagnose(pat)["finding"]
    kb = _modified_kb(lambda onto: destroy_entity(onto.Z7_FE_Machine))
    after = diagnose(pat, kb)["finding"]
    assert before == "ProcessFault(P_ForceChange)"
    assert after == "Undecidable{P_ForceChange, S_PunchForceSensor}", f"Wegnahme: erhalten {after}"


def test_adding_mustviolate_changes_diagnosis():
    pat = pattern(["Z7_FE_DAQ"])
    with_must = diagnose(pat)["finding"]
    kb = _modified_kb(lambda onto: setattr(onto.P_ForceChange, "mustViolate", []))
    without_must = diagnose(pat, kb)["finding"]
    assert with_must == "SensorFault(PunchForceSensor)"
    assert without_must == "Undecidable{P_ForceChange, S_PunchForceSensor}"


def test_edge_removal_changes_diagnosis():
    pat = pattern(["Z1", "Z5_PressForce", "Z7_FE_Machine"])
    kb = _modified_kb(lambda onto: onto.PressForce.participatesIn.remove(onto.Z5_PressForce))
    assert diagnose(pat)["finding"] == "SensorFault(PressForce)"
    assert diagnose(pat, kb)["finding"] == "UnknownCause"


def test_chains_equal_swrl_mirror():
    if C.JAVA_EXE:
        owlready2.JAVA_EXE = C.JAVA_EXE
    w_swrl = World(); onto_swrl = build(w_swrl); swrl = close_world(onto_swrl, w_swrl)
    w_chain = World(); onto_chain = build(w_chain)
    for rule in list(onto_chain.rules()):
        if "mayViolate" in str(rule):
            destroy_entity(rule)
    sync_reasoner_hermit(w_chain, infer_property_values=True, debug=0)
    chain = {c.name: sorted(r.name for r in c.mayViolate) for c in onto_chain.Cause.instances()}
    assert chain == swrl, f"Ketten {chain} ≠ SWRL {swrl}"


if __name__ == "__main__":
    ok = True
    for name, pat, expected in CASES:
        got = diagnose(pat)["finding"]
        print(f"{'GRÜN' if got == expected else 'ROT '}  {name:30s} erwartet {expected:46s} erhalten {got}")
        ok &= got == expected
    for t in (test_removal_changes_diagnosis, test_adding_mustviolate_changes_diagnosis,
              test_edge_removal_changes_diagnosis, test_chains_equal_swrl_mirror):
        try:
            t(); print(f"GRÜN  {t.__name__}")
        except Exception as e:
            ok = False; print(f"ROT   {t.__name__}: {e}")
    print("ALLE GRÜN" if ok else "FEHLER")
