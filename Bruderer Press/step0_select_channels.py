import json
import zipfile

import numpy as np
import pandas as pd

import config as C
from common import log_run, reset_run_log


def read_strokes() -> list[dict]:
    with zipfile.ZipFile(C.SRC_ZIP) as z, z.open(C.SRC_STROKES_JSONL) as f:
        strokes = [json.loads(line) for line in f if line.strip()]
    return sorted(strokes, key=lambda s: s["timestamp_ns"])


def stroke_row(s: dict) -> dict:
    row = {"stroke_counter": s["stroke_counter"]}
    for field, (prefix, _) in C.RAW_FIELDS.items():
        vals = s[field]
        width = len(str(len(vals) - 1))
        row.update({f"{prefix}_{i:0{width}d}": v for i, v in enumerate(vals)})
    return row


def main() -> None:
    reset_run_log()
    print(f"Lese {C.SRC_ZIP.name} …", flush=True)
    strokes = read_strokes()
    t = np.array([s["timestamp_ns"] for s in strokes]) / 1e9
    gaps = np.flatnonzero(np.diff(t) > C.SEGMENT_GAP_S)
    segment = np.zeros(len(strokes), dtype=int)
    for g in gaps:
        segment[g + 1:] += 1
    rows, run_nr, seg_runs = [], 0, {}
    for seg in np.unique(segment):
        idx = [i for i in np.flatnonzero(segment == seg) if i >= C.RUN_IN_STROKES]
        n_runs = len(idx) // C.STROKES_PER_RUN
        seg_runs[f"Seg{seg + 1}"] = n_runs
        for k in range(n_runs):
            run_nr += 1
            rid = f"Run_{run_nr:03d}"
            for i in idx[k * C.STROKES_PER_RUN:(k + 1) * C.STROKES_PER_RUN]:
                rows.append({"cycle_id": rid, "orig_id": rid, "is_injected": False, "injection_id": "",
                             "segment": f"Seg{seg + 1}", **stroke_row(strokes[i])})
    out = pd.DataFrame(rows)
    C.DATA_DIR.mkdir(exist_ok=True)
    out.to_csv(C.TIMESERIES_USED_CSV, index=False)
    log_run("step0_select_channels", [C.SRC_ZIP], [C.TIMESERIES_USED_CSV],
            {"Hübe in der Quelle": len(strokes), "Pausen > Grenze [s]": ", ".join(f"{d:.1f}" for d in np.diff(t)[gaps]),
             "Läufe": out["cycle_id"].nunique(), "Läufe je Segment": seg_runs,
             "Hübe in Läufen": len(out), "verworfen (Einlauf + unvollständige Blöcke)": len(strokes) - len(out),
             "Kanäle": len(C.RAW_FIELDS)},
            {"RUN_IN_STROKES": C.RUN_IN_STROKES, "STROKES_PER_RUN": C.STROKES_PER_RUN,
             "SEGMENT_GAP_S": C.SEGMENT_GAP_S})


if __name__ == "__main__":
    main()
