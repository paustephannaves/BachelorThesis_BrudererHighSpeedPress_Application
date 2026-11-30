import pandas as pd

import config as C
from common import log_run
from step3_detect import unit_of

QUIET = ("not_flagged", "no_finding")


def expectation(row, inj_expected: dict) -> tuple[str, str]:
    if row.is_learn:
        return "", "–"
    if row.is_injected:
        exp = inj_expected[row.cycle_id]
    elif row.cycle_id in C.EXPECTED_REAL:
        exp = C.EXPECTED_REAL[row.cycle_id]
    else:
        return "kein Result", "PASS" if row.finding_class in QUIET else "ABWEICHUNG"
    return exp, "PASS" if row.finding == exp else "ABWEICHUNG"


def main() -> None:
    fnd = pd.read_csv(C.FINDINGS_CSV)
    rs = pd.read_csv(C.RELATION_STATUS_CSV)
    inj = pd.read_csv(C.INJECTION_LOG_CSV)
    inj_expected = dict(zip(inj["cycle_id"], inj["expected_finding"]))
    fnd[["expected", "result"]] = fnd.apply(lambda r: pd.Series(expectation(r, inj_expected)), axis=1)
    feat = pd.read_csv(C.FEATURES_CSV).set_index("cycle_id")
    for name, col in (("force", "z1_gain_ref"), ("temp", "z2_gain_ref")):
        dev = (feat.loc[list(C.EXPECTED_REAL), col] - C.LINE_GAIN_FROM_LEARN[name]).abs().max()
        assert dev < 1e-9, f"LINE_GAIN_FROM_LEARN[{name}] weicht von {col} der Basisläufe ab ({dev:.3g})"
    tol = rs[~rs["is_learn"]].groupby("relation")["tolerance"].first()
    measured, pattern_ok, shifts, residual_ok = {}, {}, {}, {}
    for cid, parts in inj.groupby("cycle_id", sort=False):
        txt = fnd.set_index("cycle_id").loc[cid, "violated"]
        measured[cid] = {p.split(" (")[0] for p in (txt if isinstance(txt, str) else "").split(", ") if p}
        exp_pat = C.INJECTION_EXPECTED_VIOLATED.get(parts["injection_id"].iloc[0])
        pattern_ok[cid] = exp_pat is None or measured[cid] == exp_pat
    line = inj[inj["fault_type"].isin(["line_force", "line_temp"])]
    for r in line.itertuples():
        rel, col = ("Z1", "z1_residual_kN") if r.fault_type == "line_force" else ("Z2", "z2_residual_degC")
        shifts[r.cycle_id] = (rel, col, feat.loc[r.cycle_id, col] - feat.loc[r.orig_id, col])
        residual_ok[r.cycle_id] = abs(shifts[r.cycle_id][2]) <= 0.01 * tol[rel]
    fnd["result_finding"] = fnd["result"]
    extra_bad = fnd["cycle_id"].map(lambda c: not (pattern_ok.get(c, True) and residual_ok.get(c, True)))
    fnd.loc[extra_bad & (fnd["result"] == "PASS"), "result"] = "ABWEICHUNG"
    fi = fnd.set_index("cycle_id")
    real = fnd[~fnd["is_injected"] & ~fnd["is_learn"]]
    clean = real[~real["cycle_id"].isin(list(C.EXPECTED_REAL))]
    n_learn = int(fnd["is_learn"].sum())
    md = ["# Selbstprüfung (step6)", "",
          f"Lern-/Testteilung: je Segment lernen {C.N_LEARN} gleichmäßig verteilte Läufe ({n_learn} Lern-, "
          f"{len(real)} Test-Originale, {int(fnd['is_injected'].sum())} Kopien). Referenzen und Skalen stammen nur aus dem "
          f"Lernteil; alle Kennzahlen unten gelten nur für den Testteil.", ""]

    md += ["## Vorab festgelegte Erwartungen: fehlerfreie Basisläufe (N)", "| Lauf | erwartet | erhalten | verletzt | grenzwertig | Ergebnis |",
           "|---|---|---|---|---|---|"]
    for cid in list(C.EXPECTED_REAL):
        r = fi.loc[cid]
        md.append(f"| {cid} | {r.expected} | {r.finding} | {r.violated if isinstance(r.violated, str) else '–'} | "
                  f"{r.borderline if isinstance(r.borderline, str) else '–'} | {r.result} |")

    md += ["", "## Injizierte Fehler", "Gesamt = PASS nur, wenn Result, Statusmuster und (bei Änderungen entlang der "
           "Kennlinie) Residuumsprüfung passen.", "",
           "| Run | Fehler | markiert | verletzt (gemessen) | Muster wie erwartet | "
           "Result | erwartet | Result passt | Gesamt | Original unauffällig |", "|---|---|---|---|---|---|---|---|---|---|"]
    for cid, parts in inj.groupby("cycle_id", sort=False):
        r = parts.iloc[0]
        faults = "; ".join(f"{p.fault_type} {p.channel} = {p.magnitude:g}" for p in parts.itertuples())
        f = fi.loc[cid]
        exp_pat = C.INJECTION_EXPECTED_VIOLATED.get(r.injection_id)
        pat_txt = "–" if exp_pat is None else ("ja" if pattern_ok[cid] else f"nein (erwartet {sorted(exp_pat)})")
        orig_quiet = fi.loc[r.orig_id, "finding_class"] in QUIET
        md.append(f"| {cid} | {faults} | {bool(f.flagged_for_reasoning)} | {', '.join(sorted(measured[cid])) or '–'} | "
                  f"{pat_txt} | {f.finding} | {r.expected_finding} | {f.result_finding} | {f.result} | {orig_quiet} |")

    md += ["", "## Serien (je Kopie)", "| Serie | Kopie | Größe | Result | erwartet | Gesamt |", "|---|---|---|---|---|---|"]
    for cid, (sid, k) in C.DRIFT_COPIES.items():
        full = f"{C.DRIFT_SERIES[sid]['orig']}_{cid}"
        f = fi.loc[full]
        md.append(f"| {sid} | {k} | {k * C.DRIFT_SERIES[sid]['step']:g} {C.DRIFT_SERIES[sid]['unit']} | {f.finding} | "
                  f"{f.expected} | {f.result} |")
    md += ["", "## Kraft- und Temperaturänderung entlang der Kennlinie: Verschiebung des Residuums",
           "Erwartung: Die Injektion folgt der Kennlinie, das Residuum der Redundanz bleibt gleich "
           "(PASS bei |Verschiebung| ≤ 1 % der Toleranz).", "",
           "| Run | Residuum | Basislauf | Kopie | Verschiebung | Toleranz | Prüfung |", "|---|---|---|---|---|---|---|"]
    for r in line.itertuples():
        rel, col, shift = shifts[r.cycle_id]
        ok = "PASS" if residual_ok[r.cycle_id] else "ABWEICHUNG"
        md.append(f"| {r.cycle_id} | {col} | {feat.loc[r.orig_id, col]:.4f} | {feat.loc[r.cycle_id, col]:.4f} | "
                  f"{shift:+.2e} | {tol[rel]:.4g} | {ok} |")

    ev = rs[~rs["is_learn"] & rs["flagged_for_reasoning"].astype(bool)]
    near = ev[((ev["ratio"] - C.STATUS_BORDER_LOW).abs() <= 0.05) | ((ev["ratio"] - C.STATUS_BORDER_HIGH).abs() <= 0.05)]
    share_quiet = clean["finding_class"].isin(QUIET).mean()
    md += ["", "## Fehlerfreie Testläufe (Fehlalarme)",
           f"- Result-Klassen: {clean['finding_class'].value_counts().to_dict()}",
           f"- Anteil „nicht auffällig“ oder „kein Result“: {share_quiet:.0%} (Erwartung: große Mehrheit)",
           f"- Davon exakt an der Verletzungsgrenze (q = 2,00 → noch grenzwertig): "
           f"{', '.join(sorted(set(near.loc[near['cycle_id'].isin(clean['cycle_id']) & ((near['ratio'] - 2).abs() < 1e-9), 'cycle_id']))) or '–'}",
           f"- Fehlalarme: " + (", ".join(f"{r.cycle_id} → {r.finding} (verletzt: {r.violated})"
                                         for r in clean[~clean['finding_class'].isin(QUIET)].itertuples()) or "keine")]
    viol = rs[(rs["status"] == "Violated") & ~rs["is_learn"]]
    excluded = sorted(set(viol.loc[~viol["flagged_for_reasoning"].astype(bool), "cycle_id"]))
    md.append(f"- Vom Vorfilter ausgeschlossen OBWOHL eine Relation verletzt ist: {len(excluded)} "
              f"({', '.join(excluded) or '–'})")

    lim = rs[~rs["is_learn"]].groupby("relation")["tolerance"].median() * C.STATUS_BORDER_HIGH
    feats = {**C.RELATION_FEATURES, **{k: v[0] for k, v in C.DECLARED_FEATURES.items()}}
    md += ["", f"## Nachweisgrenzen je Relation (verletzt ab |Residuum| > {C.STATUS_BORDER_HIGH:g} × Toleranz, "
               f"SCALE_METHOD={C.SCALE_METHOD})", "| Relation | verletzt ab |", "|---|---|"]
    md += [f"| {rel} | {v:.4g} {unit_of(feats[rel])} |" for rel, v in lim.items()]
    floors = ", ".join(f"{v:g} {unit_of(k)} für {k}" for k, v in C.SCALE_FLOOR.items())
    md += ["", f"Hinweis: Die gelernte Toleranz ist das {C.SCALE_QUANTILE:.0%}-Quantil der Leave-one-out-Abweichungen "
               f"im Lernteil – hier aus {n_learn} Werten, also praktisch die größte Lernabweichung. "
               f"Untergrenze (config.SCALE_FLOOR): {floors or 'keine'}."]

    md += ["", "## Knappe Status (q innerhalb ±0,05 um eine Statusgrenze, markierte Runs)",
           "Liegt ein Status nahe an einer Grenze, kann eine kleine Änderung das Result ändern.", ""]
    md += [f"- {r.cycle_id}: {r.relation} q = {r.ratio:.2f} → {r.status} "
           f"(Wert {r.value:g}, Referenz {r.reference:g}, Toleranz {r.tolerance:g})" for r in near.itertuples()] or ["- keine"]

    md += ["", "## Erklärungen (aus dem Graphen, step5)"]
    for cid in list(C.EXPECTED_REAL) + list(inj["cycle_id"].unique()):
        r = fi.loc[cid]
        md += ["", f"**{cid} → {r.finding}**", "", f"{r.explanation}"]

    summary = fnd[fnd["result"].isin(["PASS", "ABWEICHUNG"])]["result"].value_counts().to_dict()
    md += ["", f"**Gesamt (bewertete Runs; Result, Statusmuster und Residuum): {summary}**", "",
           f"Davon Result allein: {fnd[fnd['result_finding'].isin(['PASS', 'ABWEICHUNG'])]['result_finding'].value_counts().to_dict()}; "
           f"Statusmuster passend: {sum(pattern_ok.values())}/{len(pattern_ok)}; "
           f"Residuumsprüfung: {sum(residual_ok.values())}/{len(residual_ok)}. "
           f"UnknownCause bezeichnet im Text den unknown fault.", "",
           f"Parameter: DETECTOR_THRESHOLD={C.DETECTOR_THRESHOLD}, TOL_FACTOR={C.TOL_FACTOR}, "
           f"SCALE_METHOD={C.SCALE_METHOD}"]
    C.SELFCHECK_REPORT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    cols = ["cycle_id", "orig_id", "is_injected", "is_learn", "finding_class", "finding", "expected", "result_finding",
            "result"]
    fnd[cols].to_csv(C.SELFCHECK_CSV, index=False)
    print("\n".join(md))
    log_run("step6_selfcheck", [C.FINDINGS_CSV, C.RELATION_STATUS_CSV, C.INJECTION_LOG_CSV, C.FEATURES_CSV],
            [C.SELFCHECK_REPORT_MD, C.SELFCHECK_CSV],
            {"Ergebnis": summary, "Anteil ruhig (fehlerfreie Testläufe)": f"{share_quiet:.0%}",
             "ausgeschlossen trotz Verletzung": len(excluded)},
            {})


if __name__ == "__main__":
    main()
