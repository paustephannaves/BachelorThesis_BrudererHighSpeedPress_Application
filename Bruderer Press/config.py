import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
EXPORT_DIR = BASE_DIR / "input"
DATA_DIR = BASE_DIR / "data"
ONTO_DIR = BASE_DIR / "ontology"

SRC_ZIP = EXPORT_DIR / "press_strokes.zip"
SRC_STROKES_JSONL = "press_strokes.jsonl"

TIMESERIES_USED_CSV = DATA_DIR / "timeseries_used.csv"
TIMESERIES_INJECTED_CSV = DATA_DIR / "timeseries_injected.csv"
INJECTION_LOG_CSV = DATA_DIR / "injection_log.csv"
FEATURES_CSV = DATA_DIR / "features.csv"
DETECTION_CSV = DATA_DIR / "detection.csv"
RELATION_STATUS_CSV = DATA_DIR / "relation_status.csv"
FINDINGS_CSV = DATA_DIR / "findings.csv"
SELFCHECK_CSV = DATA_DIR / "selfcheck.csv"
SELFCHECK_REPORT_MD = DATA_DIR / "selfcheck_report.md"
RUN_LOG_MD = DATA_DIR / "run_log.md"
ONTOLOGY_FILE = ONTO_DIR / "press_kb.owl"
ONTOLOGY_IRI = "http://example.org/press_kb.owl"
SOSA_IRI = "http://www.w3.org/ns/sosa/"
import owlready2 as _owlready2
_owlready2.onto_path.insert(0, str(ONTO_DIR))

RAW_FIELDS = {
    "punch_force": ("punch", "Kistler-Kraftmessring im Werkzeug [N], 75 Werte je Hub"),
    "press_force": ("press", "Kraftverlauf der Presse CHNTotal [kN], 1199 Werte je Hub"),
    "temp_contact": ("tc", "Thermoelement [°C], 75 Werte je Hub"),
    "temp_optical": ("to", "Pyrometer [°C], 75 Werte je Hub"),
}

SEGMENT_GAP_S = 1.0
RUN_IN_STROKES = 500
STROKES_PER_RUN = 50
EXTRUSION_WINDOW = (700, 1050)
REST_WINDOW = (50, 300)

MIN_OTHERS_FOR_REFERENCE = 2
MAD_TO_SIGMA = 1.4826
N_LEARN = MIN_OTHERS_FOR_REFERENCE + 1
LEARN_RULE = "spread"

SCALE_METHOD = os.environ.get("SCALE_METHOD", "q99")
TUKEY_INNER = 1.5
SCALE_QUANTILE = 0.99
MAD_K = 2.0
DETECTOR_THRESHOLD = 1.0

TOL_FACTOR = 1.0
STATUS_BORDER_LOW = 1.0
STATUS_BORDER_HIGH = 2.0

RELATION_FEATURES = {
    "Z1": "z1_residual_kN",
    "Z5_PressForce": "zero_press_kN",
    "Z7_FE_DAQ": "fe_daq_kN",
    "Z7_FE_Machine": "fe_machine_kN",
    "Z2": "z2_residual_degC",
    "Z7_TZ_Contact": "tz_contact_degC",
    "Z7_TZ_Optical": "tz_optical_degC",
}
SCALE_FLOOR = {"fe_machine_kN": 1.0, "z1_residual_kN": 1.0}
DECLARED_FEATURES = {}
UNIT_SUFFIXES = (("_kN", "kN"), ("_degC", "°C"))
UNIT_DEFAULT = "–"
AVAILABILITY_FLAG = []
Z3_PARTS = []
Z3_TOL = {}
STEP4_LOG_PARAMS = {}

LINE_GAIN_FROM_LEARN = {"force": 1.266158585947749, "temp": 0.4129362901296322}
PHASEB_BASE = {"Seg1": "Run_007", "Seg2": "Run_022", "Seg3": "Run_042", "Seg4": "Run_061", "Seg5": "Run_080"}
EXPECTED_REAL = {run: "nicht auffällig" for run in PHASEB_BASE.values()}

INJECTIONS = [
    ("S2", "Run_007", "punch_force", "offset", 8000.0, "N", 0.0, "SensorFault(PunchForceSensor)"),
    ("S1", "Run_022", "punch_force", "gain", 0.03, "–", 0.0, "SensorFault(PunchForceSensor)"),
    ("S3", "Run_042", "press_force", "offset", 10.0, "kN", 0.0, "SensorFault(PressForce)"),
    ("S4", "Run_061", "press_force", "gain", 0.04, "–", 0.0, "SensorFault(PressForce)"),
    ("P1", "Run_080", "punch_force", "line_force", 8.0, "kN", 0.0, "ProcessFault(P_ForceChange)"),
    ("U1", "Run_007", "punch_force", "offset", 4000.0, "N", 0.0, "Undecidable{S_PressForce, S_PunchForceSensor}"),
    ("U2", "Run_022", "punch_force", "offset", 8000.0, "N", 0.0, "UnknownCause"),
    ("U2", "Run_022", "press_force", "offset", -10.0, "kN", 0.0, "UnknownCause"),
    ("S6", "Run_080", "temp_optical", "gain", -0.10, "–", 0.0, "SensorFault(Pyrometer)"),
    ("P2", "Run_007", "temp_contact", "line_temp", 20.0, "°C", 0.0, "ProcessFault(P_TempChange)"),
]
INJECTION_EXPECTED_VIOLATED = {
    "S2": {"Z1", "Z7_FE_DAQ"},
    "S1": {"Z1", "Z7_FE_DAQ"},
    "S3": {"Z1", "Z5_PressForce", "Z7_FE_Machine"},
    "S4": {"Z1", "Z7_FE_Machine"},
    "P1": {"Z7_FE_DAQ", "Z7_FE_Machine"},
    "U1": {"Z1"},
    "U2": {"Z1", "Z5_PressForce", "Z7_FE_DAQ", "Z7_FE_Machine"},
    "S6": {"Z2", "Z7_TZ_Optical"},
    "P2": {"Z7_TZ_Contact", "Z7_TZ_Optical"},
}

INJECTIONS.append(("S3b", "Run_042", "press_force", "offset", 3.0, "kN", 0.0, "SensorFault(PressForce)"))
INJECTION_EXPECTED_VIOLATED["S3b"] = {"Z1", "Z5_PressForce"}

DRIFT_SERIES = {
    "T1": {"orig": "Run_042", "channel": "punch_force", "fault_type": "offset", "step": 800.0, "unit": "N",
           "expected": ["nicht auffällig", "NoFinding"] + ["Undecidable{S_PressForce, S_PunchForceSensor}"] * 4
                       + ["SensorFault(PunchForceSensor)"] * 4,
           "violated": [set(), set()] + [{"Z1"}] * 4 + [{"Z1", "Z7_FE_DAQ"}] * 4},
    "W1": {"orig": "Run_061", "channel": "punch_force", "fault_type": "line_force", "step": 1.0, "unit": "kN",
           "expected": ["nicht auffällig"] + ["NoFinding"] * 3 + ["ProcessFault(P_ForceChange)"] * 6,
           "violated": [set()] * 4 + [{"Z7_FE_DAQ", "Z7_FE_Machine"}] * 6},
}
DRIFT_COPIES = {}
for _sid, _s in DRIFT_SERIES.items():
    for _k in range(1, len(_s["expected"]) + 1):
        _id = f"{_sid}k{_k:02d}"
        DRIFT_COPIES[_id] = (_sid, _k)
        INJECTIONS.append((_id, _s["orig"], _s["channel"], _s["fault_type"], _k * _s["step"], _s["unit"], 0.0,
                           _s["expected"][_k - 1]))
        INJECTION_EXPECTED_VIOLATED[_id] = _s["violated"][_k - 1]

REASONER = "pellet"
_JAVA_DEFAULT = Path("/opt/homebrew/opt/openjdk/bin/java")
JAVA_EXE = os.environ.get("JAVA_EXE") or (str(_JAVA_DEFAULT) if _JAVA_DEFAULT.exists() else None)
