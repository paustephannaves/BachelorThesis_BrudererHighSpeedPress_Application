import numpy as np
import pandas as pd

import config as C
from common import log_run
from step2_features import channel_cols, window_cols


def inject_offset(cyc: pd.DataFrame, field: str, magnitude: float) -> pd.DataFrame:
    cols = channel_cols(cyc, field)
    cyc[cols] = cyc[cols] + magnitude
    return cyc


def inject_gain(cyc: pd.DataFrame, field: str, magnitude: float) -> pd.DataFrame:
    cols = channel_cols(cyc, field)
    cyc[cols] = cyc[cols] * (1 + magnitude)
    return cyc


def inject_line_force(cyc: pd.DataFrame, field: str, magnitude: float) -> pd.DataFrame:
    punch = channel_cols(cyc, "punch_force")
    peak = cyc[punch].max(axis=1)
    cyc[punch] = cyc[punch].mul(1 + magnitude * 1000.0 / peak, axis=0)
    win = window_cols(cyc, C.EXTRUSION_WINDOW)
    p = cyc[win]
    lo, hi = p.min(axis=1), p.max(axis=1)
    shape = p.sub(lo, axis=0).div(hi - lo, axis=0)
    cyc[win] = p + shape * (C.LINE_GAIN_FROM_LEARN["force"] * magnitude)
    return cyc


def inject_line_temp(cyc: pd.DataFrame, field: str, magnitude: float) -> pd.DataFrame:
    tc, to = channel_cols(cyc, "temp_contact"), channel_cols(cyc, "temp_optical")
    cyc[tc] = cyc[tc] + magnitude
    cyc[to] = cyc[to] + C.LINE_GAIN_FROM_LEARN["temp"] * magnitude
    return cyc


FAULTS = {"gain": inject_gain, "offset": inject_offset, "line_force": inject_line_force, "line_temp": inject_line_temp}
FAULT_ORDER = ["gain", "offset", "line_force", "line_temp"]


def main() -> None:
    ts = pd.read_csv(C.TIMESERIES_USED_CSV, dtype={"injection_id": str})
    ts["injection_id"] = ts["injection_id"].fillna("")
    copies, log = [], []
    inj = pd.DataFrame(C.INJECTIONS, columns=["injection_id", "orig_id", "channel", "fault_type", "magnitude", "unit",
                                              "t0_s", "expected_finding"])
    for inj_id, parts in inj.groupby("injection_id", sort=False):
        if parts["orig_id"].nunique() > 1 or parts["expected_finding"].nunique() > 1:
            raise SystemExit(f"{inj_id}: alle Einträge brauchen dasselbe Original und denselben erwarteten Befund")
        orig = parts["orig_id"].iloc[0]
        cyc = ts[ts["cycle_id"] == orig].copy()
        if cyc.empty:
            raise SystemExit(f"{orig} nicht gefunden")
        new_id = f"{orig}_{inj_id}"
        value_cols = [c for f in C.RAW_FIELDS for c in channel_cols(cyc, f)]
        cyc[value_cols] = cyc[value_cols].astype(float)
        for p in parts.sort_values("fault_type", key=lambda s: s.map(FAULT_ORDER.index)).itertuples():
            before = cyc[value_cols].copy()
            cyc = FAULTS[p.fault_type](cyc, p.channel, p.magnitude)
            log.append({"injection_id": inj_id, "cycle_id": new_id, "orig_id": orig, "channel": p.channel,
                        "fault_type": p.fault_type, "magnitude": p.magnitude, "unit": p.unit, "t0_s": p.t0_s,
                        "expected_finding": p.expected_finding,
                        "rows_changed": int((np.abs(cyc[value_cols] - before) > 0).any(axis=1).sum())})
        cyc["cycle_id"] = new_id
        cyc["is_injected"] = True
        cyc["injection_id"] = inj_id
        copies.append(cyc)
    out = pd.concat([ts] + copies, ignore_index=True)
    out.to_csv(C.TIMESERIES_INJECTED_CSV, index=False)
    pd.DataFrame(log, columns=["injection_id", "cycle_id", "orig_id", "channel", "fault_type", "magnitude", "unit",
                               "t0_s", "expected_finding", "rows_changed"]).to_csv(C.INJECTION_LOG_CSV, index=False)
    log_run("step1_inject_faults", [C.TIMESERIES_USED_CSV], [C.TIMESERIES_INJECTED_CSV, C.INJECTION_LOG_CSV],
            {"Originalläufe": ts["cycle_id"].nunique(), "injizierte Kopien": len(copies),
             "Kopien": ", ".join(f"{r['cycle_id']} ({r['fault_type']} {r['channel']} {r['magnitude']:+g} {r['unit']})"
                                 for r in log) or "keine"},
            {"INJECTIONS": len(C.INJECTIONS)})


if __name__ == "__main__":
    main()
