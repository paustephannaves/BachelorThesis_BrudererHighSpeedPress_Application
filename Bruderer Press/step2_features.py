from __future__ import annotations

import numpy as np
import pandas as pd

import config as C
from common import learn_mask, log_run

KEYS = ["cycle_id", "orig_id", "is_injected", "injection_id", "segment"]
STROKE_FEATURES = ["fe_daq_kN", "fe_machine_kN", "zero_press_kN", "tz_contact_degC", "tz_optical_degC"]
LINES = {"z1": ("fe_daq_kN", "fe_machine_kN", "z1_residual_kN"),
         "z2": ("tz_contact_degC", "tz_optical_degC", "z2_residual_degC")}


def channel_cols(ts: pd.DataFrame, field: str) -> list[str]:
    return [c for c in ts.columns if c.startswith(C.RAW_FIELDS[field][0] + "_")]


def window_cols(ts: pd.DataFrame, window: tuple[int, int]) -> list[str]:
    lo, hi = window
    return [c for c in channel_cols(ts, "press_force") if lo <= int(c.split("_")[1]) <= hi]


def stroke_features(ts: pd.DataFrame) -> pd.DataFrame:
    st = ts[KEYS].copy()
    st["fe_daq_kN"] = ts[channel_cols(ts, "punch_force")].max(axis=1) / 1000.0
    st["fe_machine_kN"] = ts[window_cols(ts, C.EXTRUSION_WINDOW)].max(axis=1)
    st["zero_press_kN"] = ts[window_cols(ts, C.REST_WINDOW)].mean(axis=1)
    st["tz_contact_degC"] = ts[channel_cols(ts, "temp_contact")].mean(axis=1)
    st["tz_optical_degC"] = ts[channel_cols(ts, "temp_optical")].mean(axis=1)
    return st


def affine_fit(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    ok = ~np.isnan(x) & ~np.isnan(y)
    if ok.sum() < 5:
        return np.nan, np.nan
    g, a = np.polyfit(x[ok], y[ok], 1)
    return float(g), float(a)


def main() -> None:
    ts = pd.read_csv(C.TIMESERIES_INJECTED_CSV, dtype={"injection_id": str})
    ts["injection_id"] = ts["injection_id"].fillna("")
    st = stroke_features(ts)
    df = st.groupby("cycle_id", sort=False).agg(
        orig_id=("orig_id", "first"), is_injected=("is_injected", "first"), injection_id=("injection_id", "first"),
        config=("segment", "first"), n_strokes=("orig_id", "size"),
        **{f: (f, "mean" if f == "fe_machine_kN" else "median") for f in STROKE_FEATURES}).reset_index()
    df["is_injected"] = df["is_injected"].astype(bool)

    df["is_learn"] = learn_mask(df)
    if df.loc[df["is_injected"], "orig_id"].isin(df.loc[df["is_learn"], "orig_id"]).any():
        raise SystemExit("Injektion auf einem Lernlauf – Originale in config.INJECTIONS auf Testläufe legen")

    learn_runs = df.loc[df["is_learn"], "cycle_id"]
    learn_st = st[st["cycle_id"].isin(learn_runs)]
    global_fit = {}
    for z, (xf, yf, rf) in LINES.items():
        global_fit[z] = affine_fit(learn_st[xf].to_numpy(), learn_st[yf].to_numpy())
        fits = {o: affine_fit(learn_st.loc[learn_st["orig_id"] != o, xf].to_numpy(),
                              learn_st.loc[learn_st["orig_id"] != o, yf].to_numpy()) for o in df["orig_id"].unique()}
        df[f"{z}_gain_ref"] = df["orig_id"].map(lambda o: fits[o][0])
        df[f"{z}_intercept_ref"] = df["orig_id"].map(lambda o: fits[o][1])
        ref = df.set_index("cycle_id")
        res = st[yf] - (st["cycle_id"].map(ref[f"{z}_intercept_ref"]) + st["cycle_id"].map(ref[f"{z}_gain_ref"]) * st[xf])
        df[rf] = df["cycle_id"].map(res.groupby(st["cycle_id"]).median())

    front = ["cycle_id", "orig_id", "is_injected", "is_learn", "injection_id", "config"]
    df = df[front + [c for c in df.columns if c not in front]]
    df.to_csv(C.FEATURES_CSV, index=False)
    per_seg = df[~df["is_injected"]].groupby("config")["is_learn"].agg(["sum", "size"])
    log_run("step2_features", [C.TIMESERIES_INJECTED_CSV], [C.FEATURES_CSV],
            {"Läufe": len(df), "davon injiziert": int(df["is_injected"].sum()),
             "Lern-/Testläufe (Originale)": f"{int(df['is_learn'].sum())} / {int((~df['is_learn'] & ~df['is_injected']).sum())}",
             "Konfigurationen (Segmente)": df["config"].nunique(),
             "Lern-/Testläufe je Segment": ", ".join(f"{s}: {int(r['sum'])}/{int(r['size'] - r['sum'])}"
                                                     for s, r in per_seg.iterrows()),
             "Z1-Kennlinie global (Lernhübe)": f"a = {global_fit['z1'][1]:.3f} kN, g = {global_fit['z1'][0]:.4f}",
             "Z2-Kennlinie global (Lernhübe)": f"a2 = {global_fit['z2'][1]:.3f} °C, g2 = {global_fit['z2'][0]:.4f}"},
            {"EXTRUSION_WINDOW": C.EXTRUSION_WINDOW, "REST_WINDOW": C.REST_WINDOW,
             "STROKES_PER_RUN": C.STROKES_PER_RUN, "N_LEARN": C.N_LEARN})


if __name__ == "__main__":
    main()
