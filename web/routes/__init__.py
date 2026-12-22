"""Các nhóm API, mỗi file một blueprint."""
from . import admin, auth, duel, maps, play, stats

BLUEPRINTS = [m.bp for m in (auth, play, maps, stats, duel, admin)]
