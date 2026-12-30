"""Navne, der bruges flere steder."""

DOMAIN = "postmate"
PANEL_URL = "postmate"
STATIC_URL = "/postmate_static"
STORAGE_KEY = DOMAIN
STORAGE_VERSION = 1
SIGNAL = f"{DOMAIN}_changed"
OUT = "POSTMATE_OUT:"
SOLVED = "POSTMATE_SOLVED:"  # {id}
FED = "POSTMATE_FED:"  # {id}:{måltid}
CARED = "POSTMATE_CARED:"  # {id}:{pleje}
PILL = "POSTMATE_PILL:"  # {id}:{dosis}
RIDE = "POSTMATE_RIDE:"  # {id}:{dag}: jeg tager turen
CANT = "POSTMATE_CANT:"  # {id}:{dag}: jeg kan ikke
BAG = "POSTMATE_BAG:"  # {dagen}:{person}
TASK_DONE = "POSTMATE_TASK:"
STAR_OK = "POSTMATE_STAR:"
STAR_NO = "POSTMATE_STARNO:"
SERVED = "POSTMATE_SERVED:"  # det købte er givet
KEEP = "POSTMATE_KEEP:"  # pakken bliver og skal ikke retur
GIFT = "POSTMATE_GIFT:"  # køb en gave, som opgave
ANSWER = "POSTMATE_ANSWER:"
FILES = "postmate"  # mappen i /config med billeder af opgaver, der venter på et ja
BACKUP = 1  # udgaven af indholdet i en backup
