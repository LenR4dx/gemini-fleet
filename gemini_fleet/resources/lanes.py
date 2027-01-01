"""Local opt-in and opt-out settings for independent resource lanes."""

from ..config import STATE_DIR, atomic_write_json, read_json

LANES = ("web", "pi-oauth", "pi-api-key", "agy", "colab")
LANES_FILE = STATE_DIR / "resource_lanes.json"


def load_lanes() -> dict[str, bool]:
    data = read_json(LANES_FILE, {})
    if not isinstance(data, dict):
        data = {}
    return {name: data.get(name) is not False for name in LANES}


def set_lane(name: str, enabled: bool) -> dict[str, bool]:
    if name not in LANES:
        raise ValueError("unknown resource lane")
    lanes = load_lanes()
    lanes[name] = enabled
    atomic_write_json(LANES_FILE, lanes)
    return lanes
