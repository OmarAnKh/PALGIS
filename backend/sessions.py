"""One conversation per browser.

The browser makes a random id once, keeps it in localStorage and sends it with every request
in the X-Session-Id header. Here we keep, for each id, the agent's Session (study area,
results, history) and the chat messages shown on screen. Everything is in memory:
restarting the server starts every conversation again.
"""
import re
import threading
import time
from dataclasses import dataclass, field

from agent.session import Session

MAX_IDLE_S = 12 * 3600          # forget conversations unused for 12 hours
SESSION_ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")


@dataclass
class UserState:
    session: Session = field(default_factory=Session)
    messages: list = field(default_factory=list)       # what the chat shows: questions and answers
    answer_reports: list = field(default_factory=list)  # one snapshot per answer (backend/answer_report.py)
    lock: threading.Lock = field(default_factory=threading.Lock)  # one request at a time per user
    last_used: float = field(default_factory=time.time)


_users: dict[str, UserState] = {}
_users_lock = threading.Lock()


def get_user(session_id: str) -> UserState:
    """The state for this browser (created the first time)."""
    with _users_lock:
        now = time.time()
        for old in [k for k, u in _users.items() if now - u.last_used > MAX_IDLE_S]:
            del _users[old]
        user = _users.setdefault(session_id, UserState())
        user.last_used = now
        return user


def area_json(area: dict | None) -> dict | None:
    """The study area as plain JSON for the app."""
    if not area:
        return None
    locality = area.get("locality")
    return {"kind": area["kind"], "name": area["name"], "name_en": area.get("name_en", ""),
            "geometry": area["geometry"], "point": list(area["point"]), "radius_m": area["radius_m"],
            "bbox": list(area["bbox"]), "approximate": area["approximate"], "source": area["source"],
            "locality": {k: locality.get(k) for k in ("pcbs_code", "name_ar", "name_en", "governorate")}
            if locality else None}


def state_json(user: UserState) -> dict:
    """Everything the app needs to draw the screen."""
    S = user.session
    return {"study_area": area_json(S.study_area), "view": S.view, "messages": user.messages,
            "has_report": S.report is not None, "default_radius_m": S.default_radius_m,
            "route_points": {k: list(v) for k, v in S.route_points.items()}}
