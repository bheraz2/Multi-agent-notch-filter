"""Shared helpers for the handoff scripts (stdlib only, Python 3.8+)."""
import datetime as _dt
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HANDOFF = ROOT / "handoff"
EVENTS = ROOT / "logs" / "events.jsonl"
SCHEMA = json.loads((ROOT / "interfaces" / "handoff.schema.json").read_text())

AGENTS = SCHEMA["$defs"]["agent"]["enum"]
TYPES = SCHEMA["properties"]["type"]["enum"]
STATUSES = SCHEMA["properties"]["status"]["enum"]
SEVERITIES = SCHEMA["properties"]["issues"]["items"]["properties"]["severity"]["enum"]
ARTIFACT_RE = re.compile(SCHEMA["$defs"]["artifact"]["properties"]["path"]["pattern"])


def now():
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


def sha256(rel_path):
    return hashlib.sha256((ROOT / rel_path).read_bytes()).hexdigest()


def run_id():
    f = HANDOFF / "RUN_ID"
    if not f.exists():
        HANDOFF.mkdir(exist_ok=True)
        f.write_text(_dt.datetime.now().strftime("run-%Y%m%d-%H%M%S") + "\n")
    return f.read_text().strip()


def next_msg_id():
    ids = [int(p.name[2:5]) for p in HANDOFF.glob("H-[0-9][0-9][0-9]_*.json")]
    return f"H-{(max(ids) + 1 if ids else 1):03d}"


def log_event(actor, event, detail=None):
    EVENTS.parent.mkdir(exist_ok=True)
    rec = {"ts": now(), "run_id": run_id(), "actor": actor, "event": event, "detail": detail or {}}
    with EVENTS.open("a") as f:
        f.write(json.dumps(rec, separators=(",", ":")) + "\n")
    return rec


def changed_sources(msg):
    """Design files named by a message that differ from what it hashed. sim/ is excluded:
    those are outputs of a run, and any later compile or simulation rewrites them."""
    out = []
    for a in msg.get("inputs", []) + msg.get("outputs", []):
        path = a.get("path", "")
        if path.startswith("sim/"):
            continue
        f = ROOT / path
        if not f.exists() or sha256(path) != a.get("sha256"):
            out.append(path)
    return out


def validate(msg, check_hashes=True):
    """Return a list of problems (empty list = valid). Mirrors handoff.schema.json."""
    p = []
    props = SCHEMA["properties"]
    for k in SCHEMA["required"]:
        if k not in msg:
            p.append(f"missing required field '{k}'")
    for k in msg:
        if k not in props:
            p.append(f"unknown field '{k}'")
    if msg.get("schema_version") != "1.0":
        p.append("schema_version must be '1.0'")
    if not re.fullmatch(r"H-\d{3}", str(msg.get("msg_id", ""))):
        p.append("msg_id must look like H-001")
    if msg.get("reply_to") is not None and not re.fullmatch(r"H-\d{3}", str(msg["reply_to"])):
        p.append("reply_to must look like H-001 or be null")
    if not isinstance(msg.get("iteration"), int) or msg.get("iteration", 0) < 1:
        p.append("iteration must be an integer >= 1")
    for k in ("from", "to"):
        if msg.get(k) not in AGENTS:
            p.append(f"'{k}' must be one of {AGENTS}")
    if msg.get("type") not in TYPES:
        p.append(f"type must be one of {TYPES}")
    if msg.get("status") not in STATUSES:
        p.append(f"status must be one of {STATUSES}")
    if len(msg.get("summary", "")) > props["summary"]["maxLength"]:
        p.append("summary longer than 400 chars -- put detail in a file and reference it")
    if msg.get("type") == "task":
        t = msg.get("task")
        if not isinstance(t, dict) or not t.get("goal") or not t.get("acceptance"):
            p.append("task messages need task.goal and task.acceptance")
    for k in ("inputs", "outputs"):
        for a in msg.get(k, []):
            if not ARTIFACT_RE.match(a.get("path", "")):
                p.append(f"{k}: path '{a.get('path')}' outside allowed folders")
            elif check_hashes:
                f = ROOT / a["path"]
                if not f.exists():
                    p.append(f"{k}: {a['path']} does not exist")
                elif sha256(a["path"]) != a.get("sha256"):
                    p.append(f"{k}: {a['path']} changed since message was written (stale hash)")
    for i, iss in enumerate(msg.get("issues", [])):
        if iss.get("severity") not in SEVERITIES:
            p.append(f"issues[{i}].severity invalid")
        if iss.get("suspected_owner") not in AGENTS:
            p.append(f"issues[{i}].suspected_owner invalid")
        if not iss.get("summary"):
            p.append(f"issues[{i}].summary missing")
    if msg.get("next_suggested") not in AGENTS + [None]:
        p.append("next_suggested invalid")
    return p
