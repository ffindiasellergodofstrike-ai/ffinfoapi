import os

RELEASEVERSION = os.getenv("FREE_FIRE_RELEASE_VERSION", "OB55")
DEBUG = os.getenv("FREE_FIRE_DEBUG", "False").lower() in ("true", "1", "t")
