"""Shared constants: navigation, vocabularies and map reference points."""

NAV_ITEMS = [("dashboard", "Dashboard", "grid"), ("map_view", "Map View", "map"),
             ("incidents", "Incident Reports", "file"), ("risk_assessment", "Risk Assessment", "alert"),
             ("resources", "Emergency Resources", "plus-box"), ("settings", "Settings", "gear")]
# Routes under these items keep the item highlighted.
NAV_GROUPS = {"settings": {"settings", "user_roles", "admin", "change_password"},
              "incidents": {"incidents", "new_incident", "incident_detail", "edit_incident"}}

RISKS = ["High Risk", "Medium Risk", "Low Risk"]
STATUSES = ["Open", "Dispatched", "Resolved"]
TYPES = ["Structure Fire", "Grass Fire", "Electrical Fire", "Other"]
MUNICIPALITIES = ["Naga City", "Pili", "Iriga", "Tigaon"]
RISK_COLORS = {"high": "#B94352", "medium": "#A87614", "low": "#2D7D4F"}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
# Alarm levels used by fire responders, from smallest to largest response.
ALARM_LEVELS = ["1st Alarm", "2nd Alarm", "3rd Alarm", "4th Alarm", "5th Alarm",
                "Task Force Alpha", "Task Force Bravo", "Task Force Charlie", "Task Force Delta", "General Alarm"]

CAUSES = ["Electrical short circuit", "Cooking / LPG", "Unattended open flame", "Cigarette / smoking",
          "Grass / waste burning", "Faulty appliance", "Arson (suspected)", "Under investigation"]

# Demonstration barangay names (not an official list).
BARANGAYS = {
    "Naga City": ["Abella", "Bagumbayan Norte", "Balatas", "Calauag", "Concepcion Pequeña", "Dayangdang",
                  "Del Rosario", "Sabang", "Tinago", "Triangulo"],
    "Pili": ["Anayan", "Himaao", "Curry", "Palestina", "Sagurong", "San Jose"],
    "Iriga": ["San Francisco", "San Isidro", "Santa Cruz", "Poblacion", "San Roque", "San Miguel"],
    "Tigaon": ["Poblacion", "San Isidro", "San Juan", "Santo Niño", "Santa Cruz"],
}
MUNI_CENTERS = {"Naga City": (13.6218, 123.1948), "Pili": (13.5820, 123.2760),
                "Iriga": (13.4222, 123.4117), "Tigaon": (13.6358, 123.5036)}
# A pinned incident location must be inside this box (roughly Camarines Sur).
MAP_BOUNDS = {"south": 13.0, "west": 122.5, "north": 14.2, "east": 124.2}
HYDRANTS = [(13.6150, 123.2000), (13.5900, 123.2650), (13.4300, 123.4000), (13.6300, 123.4900)]

ROLES = ["Station Commander", "Dispatcher", "Fire Investigator", "Report Encoder",
         "Provincial Administrator", "System Administrator"]
STATION_OPTIONS = ["Naga City Fire Station", "Pili Fire Station", "Iriga Fire Station", "Tigaon Fire Station",
                   "Provincial Operations Center", "Provincial Office", "IT Unit"]

# Role-based access control. Anything not listed is denied.
# "resources.manage" = mark units out of service / available and set personnel on duty.
_ALL = {"incident.create", "incident.edit", "incident.delete", "incident.dispatch", "users.manage", "resources.manage"}
PERMISSIONS = {
    "Station Commander": set(_ALL),
    "Provincial Administrator": set(_ALL),
    "System Administrator": set(_ALL),
    "Dispatcher": {"incident.create", "incident.edit", "incident.dispatch"},
    "Fire Investigator": {"incident.create", "incident.edit"},
    "Report Encoder": {"incident.create", "incident.edit"},
}
