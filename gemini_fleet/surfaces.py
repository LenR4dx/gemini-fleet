"""Consumer and Gemini Enterprise surface detection.

Consumer Fleet talks to ``https://gemini.google.com`` with integer ``authuser``
indexes. Gemini Enterprise / Business redirects to
``https://enterprise.gemini.google.com/cid/<config>`` (or the workforce-identity
host) and is a separate backend. This module only parses URLs and builds stable
local state keys. It does not embed organization ids, cookies, or API keys.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

SURFACE_CONSUMER = "consumer"
SURFACE_ENTERPRISE = "enterprise"

CONSUMER_ORIGIN = "https://gemini.google.com"
ENTERPRISE_ORIGINS = (
    "https://enterprise.gemini.google.com",
    "https://enterprise.gemini.cloud.google",
)
ALLOWED_ORIGINS = (CONSUMER_ORIGIN, *ENTERPRISE_ORIGINS)

_CID_RE = re.compile(
    r"/cid/([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})"
)
_AUTHUSER_RE = re.compile(r"/u/(\d+)(?:/|$)")
_TASK_RE = re.compile(r"/sessions?/([0-9]{4,})")
_CONSUMER_CONV_RE = re.compile(r"/app/([0-9a-f]+)")


@dataclass(frozen=True)
class FleetUrl:
    """Parsed Fleet tab URL. ``surface`` is empty when the URL is not a Fleet origin."""

    surface: str
    origin: str
    acct: int | None
    cid: str | None
    task_id: str | None
    sorry: bool


def parse_fleet_url(url: str | None) -> FleetUrl:
    """Classify a browser URL as consumer, enterprise, or unrelated."""
    raw = str(url or "").strip()
    try:
        parts = urlsplit(raw)
        origin = f"{parts.scheme}://{parts.netloc}"
        if parts.username is not None or parts.password is not None or origin not in ALLOWED_ORIGINS:
            origin = ""
        path = parts.path
    except ValueError:
        origin, path = "", ""
    sorry = "/sorry" in path
    if not origin:
        return FleetUrl("", "", None, None, None, sorry)
    surface = SURFACE_ENTERPRISE if origin in ENTERPRISE_ORIGINS else SURFACE_CONSUMER
    acct_m = _AUTHUSER_RE.search(path)
    acct = int(acct_m.group(1)) if acct_m else (0 if surface == SURFACE_ENTERPRISE else None)
    cid_m = _CID_RE.search(path)
    task_m = _TASK_RE.search(path) if surface == SURFACE_ENTERPRISE else None
    conv_m = _CONSUMER_CONV_RE.search(path) if surface == SURFACE_CONSUMER else None
    task_id = None
    if task_m:
        task_id = task_m.group(1)
    elif conv_m:
        task_id = conv_m.group(1)
    return FleetUrl(
        surface=surface,
        origin=origin,
        acct=acct,
        cid=cid_m.group(1) if cid_m else None,
        task_id=task_id,
        sorry=sorry,
    )


def is_fleet_url(url: str | None) -> bool:
    """True for a consumer or enterprise Gemini tab that is not a ``/sorry`` gate."""
    info = parse_fleet_url(url)
    return bool(info.surface) and not info.sorry


def is_allowed_origin(origin: str | None) -> bool:
    """True for the consumer origin or a known Enterprise origin."""
    return str(origin or "") in ALLOWED_ORIGINS


def hub_rank(url: str, title: str = "", keep: str = "") -> int:
    """Rank a tab as a Fleet hub. ``0`` means the tab must never receive ``eval``.

    Higher wins: panel title, keep-live, bare hub (``/u/0/app`` or ``/cid/<id>``),
    then any other in-origin chat. ``/sorry`` and unrelated hosts rank ``0``.
    """
    info = parse_fleet_url(url)
    if not info.surface or info.sorry:
        return 0
    if "Gemini Fleet Control Panel" in str(title or ""):
        return 4
    if str(keep or "") == "live":
        return 3
    if info.surface == SURFACE_CONSUMER:
        bare = str(url or "").split("?", 1)[0].split("#", 1)[0].rstrip("/")
        if bare in (f"{CONSUMER_ORIGIN}/u/0/app", f"{CONSUMER_ORIGIN}/app"):
            return 2
        return 1
    if info.cid and not info.task_id:
        return 2
    return 1


def state_key(acct: int, conv_id: str, surface: str = SURFACE_CONSUMER) -> str:
    """Local telemetry key. Enterprise keys are prefixed so authuser 0 cannot collide."""
    cid = str(conv_id or "").replace("c_", "", 1)
    if surface == SURFACE_ENTERPRISE:
        return f"ent:{int(acct)}:{cid}"
    return f"{int(acct)}:{cid}"


def prefer_state_key(convs: dict | None, acct: int, conv_id: str) -> str:
    """Return the key that already holds this conversation, defaulting to the consumer key."""
    cid = str(conv_id or "").replace("c_", "", 1)
    consumer = f"{int(acct)}:{cid}"
    enterprise = f"ent:{int(acct)}:{cid}"
    if isinstance(convs, dict) and enterprise in convs and consumer not in convs:
        return enterprise
    return consumer


def item_surface(item: dict | None, ambient: str = SURFACE_CONSUMER) -> str:
    """Resolve a tracked worker's backend.

    An explicit ``surface`` always wins. Untagged numeric task ids follow the
    attached tab. Hex consumer conversation ids stay on the consumer backend.
    """
    raw = str((item or {}).get("surface") or "")
    if raw in (SURFACE_CONSUMER, SURFACE_ENTERPRISE):
        return raw
    conv = str((item or {}).get("convId") or "")
    if ambient == SURFACE_ENTERPRISE and (conv == "" or conv.isdigit()):
        return SURFACE_ENTERPRISE
    return SURFACE_CONSUMER


def worker_url(surface: str, acct: int, conv_id: str | None, cid: str | None = None) -> str | None:
    """Build a local navigation URL. Enterprise URLs include ``cid`` only when already known."""
    if not conv_id:
        return None
    if surface == SURFACE_ENTERPRISE:
        task = str(conv_id)
        if cid:
            return f"{ENTERPRISE_ORIGINS[0]}/cid/{cid}/sessions/{task}"
        return f"{ENTERPRISE_ORIGINS[0]}/sessions/{task}"
    return f"{CONSUMER_ORIGIN}/u/{int(acct)}/app/{conv_id}"
