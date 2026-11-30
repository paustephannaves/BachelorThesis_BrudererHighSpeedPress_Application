QUANTITIES = {"F_E": "Fließpresskraft am Stempel", "T_Z": "Temperatur der Umformzone"}
CHAINS = {"DAQ": "externe Kraftmesskette (Kistler)", "Machine": "Kraftmessung der Presse",
          "Contact": "berührende Temperaturmessung", "Optical": "berührungslose Temperaturmessung"}
SOSA_OBSERVES = ["PunchForceSensor", "PressForce", "ThermoElement", "Pyrometer"]
ACTUATABLE = []
CHANNELS = {
    "PunchForceSensor": ("F_E", "DAQ", "Kistler-Kraftmessring im Werkzeug"),
    "PressForce": ("F_E", "Machine", "Pressenkraft im Fließpressfenster"),
    "ThermoElement": ("T_Z", "Contact", "Thermoelement"),
    "Pyrometer": ("T_Z", "Optical", "Pyrometer"),
}
RELATIONS = {
    "Z1": ("Pressenkraft ≈ a + g · Kistlerkraft (Redundanz)", ["PunchForceSensor", "PressForce"], False),
    "Z5_PressForce": ("Nullpunkt Pressenkraft im Band", ["PressForce"], False),
    "Z7_FE_DAQ": ("Kraftniveau (Kistler) im Konfigurationsband", ["PunchForceSensor"], True),
    "Z7_FE_Machine": ("Kraftniveau (Presse) im Konfigurationsband", ["PressForce"], True),
    "Z2": ("Pyrometer ≈ a + g · Thermoelement (Redundanz)", ["ThermoElement", "Pyrometer"], False),
    "Z7_TZ_Contact": ("Temperatur (Thermoelement) im Konfigurationsband", ["ThermoElement"], True),
    "Z7_TZ_Optical": ("Temperatur (Pyrometer) im Konfigurationsband", ["Pyrometer"], True),
}
PROCESS_CAUSES = {
    "P_ForceChange": ("echte Änderung der Fließpresskraft", ["F_E"], ["Z7_FE_DAQ", "Z7_FE_Machine"]),
    "P_TempChange": ("echte Änderung der Temperatur der Umformzone", ["T_Z"], ["Z7_TZ_Contact", "Z7_TZ_Optical"]),
}
SENSOR_MUST = {}
