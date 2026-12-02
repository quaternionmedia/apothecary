"""A joe and an alfred that answer as each does, for the member windows' tests: joe's
workshop routes (joe-listen's api.py, /api/workshop/*) and alfred's (/workshop/*), each
keeping what it is sent in memory. ``joe`` and ``alfred`` are apps a hub can start
(``uvicorn member_fakes:joe --app-dir tests``); ``a_joe`` and ``an_alfred`` make one
whose sends a test reads. Each says it follows the hub ``MEMBER_FAKES_HUB`` names, as a
hub that starts it tells it.
"""

from __future__ import annotations

import os
from typing import Any, Dict, List

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

HUB = os.environ.get("MEMBER_FAKES_HUB", "http://127.0.0.1:6283")
# The hub's pictures alfred lists along its latest job, by their path under the hub's
# picture folder: ``MEMBER_FAKES_PICTURES``, comma-separated, as a test put them there.
PICTURES = [p for p in os.environ.get("MEMBER_FAKES_PICTURES", "captures/a.jpg").split(",") if p]
MACHINE = {
    "kind": "printer",
    "port": "/dev/ttyUSB0",
    "path": "printer_1.frame_system.mainboard",
    "identity": "A106",
}
MIC = {
    "index": 6,
    "name": "UHD 4K Camera: USB Audio (hw:2,0)",
    "channels": 2,
    "default": False,
    "hostapi": "ALSA",
}
DEVICES = [MIC, {**MIC, "index": 16, "name": "default", "default": True}]


def a_joe(heard: List[Any]) -> FastAPI:
    """joe's workshop routes, in the shapes joe answers (joe-listen's api.py)."""
    fake = FastAPI()
    kept: Dict[str, Any] = {
        "hub": HUB,
        "machine": None,
        "device": None,
        "start": False,
    }
    held = {
        "token": None,
        "started": False,
        "refuse_token": False,
        "heard": None,
        "last_observation": None,
    }
    chosen: set = set()

    def settings():
        return {
            **kept,
            "window_seconds": 10.0,
            "source": "microphone",
            "token": {
                "set": held["token"] is not None,
                "from": "page" if held["token"] else None,
                "kept_for": None,
            },
            # Where each came from, as joe says it: the page that kept it, else the default.
            "from": {
                name: "page" if name in chosen else "default"
                for name in ("hub", "machine", "device", "window", "start", "source")
            },
            "hosts": [],
            "problems": [],
            "listener": {"started": held["started"]},
        }

    @fake.get("/api/workshop")
    def state():
        return {
            "started": held["started"],
            "hub": kept["hub"],
            "following": {"connected": held["started"], "error": None},
            "listening": {
                "on": False,
                "why": "no job running" if held["started"] else "not started",
            },
            "posting": {
                "on": True,
                "counts": {"windows": 0, "posted": 0, "accepted": 0, "refused": 0, "failed": 0},
            },
            "jobs": [],
            "heard": held["heard"],
            "last_observation": held["last_observation"],
        }

    @fake.get("/api/workshop/settings")
    def read():
        return settings()

    @fake.put("/api/workshop/settings")
    async def keep(request: Request):
        changes = await request.json()
        heard.append(("settings", changes))
        kept.update(changes)
        chosen.update(name for name, value in changes.items() if value is not None)
        chosen.difference_update(name for name, value in changes.items() if value is None)
        return settings()

    @fake.put("/api/workshop/token")
    async def token(request: Request):
        body = await request.json()
        if held["refuse_token"]:
            raise HTTPException(422, detail="joe keeps no token for a hub it does not follow")
        heard.append(("token", body["token"]))
        held["token"] = body["token"]
        return settings()

    @fake.post("/api/workshop/start")
    def start():
        held["started"] = True
        return state()

    @fake.post("/api/workshop/stop")
    def stop():
        held["started"] = False
        return state()

    @fake.get("/api/workshop/machines")
    def machines():
        return {"hub": kept["hub"], "machines": [MACHINE], "error": None}

    @fake.post("/api/voice/level")
    def level(duration: float = 1.0, device: str | None = None):
        heard.append(("level", device))
        named = next((d for d in DEVICES if str(d["index"]) == device), None)
        return {
            "device": int(device) if device else 16,
            "name": named["name"] if named else "default",
            "peak": 0.25,
            "rms": 0.05,
            "silent": False,
        }

    @fake.get("/api/voice/devices")
    def devices():
        return {
            "devices": DEVICES,
            "microphone_available": True,
        }

    fake.state.held = held
    return fake


def an_alfred(heard: List[Any]) -> FastAPI:
    """alfred's workshop routes, in the shapes its control routes answer, refusing a
    write that does not say it is JSON (415 ``json_required``), body or none, as alfred
    does."""
    fake = FastAPI()
    held = {"following": True, "start": True, "token": None}
    jobs = [
        {
            "id": f"job-{n}",
            "kind": "print",
            "part": "footpedal",
            "machine": "printer_1.frame_system.mainboard",
            "outcome": "done",
            "running": False,
            "started_at": "2026-11-29T20:00:00+00:00",
            "finished_at": "2026-11-29T20:20:00.400000+00:00",
            "seconds": 1200.4,
            "watched": n == 0,
        }
        for n in range(14)
    ]

    @fake.middleware("http")
    async def json_required(request: Request, call_next):
        said = request.headers.get("content-type", "").split(";")[0].strip().lower()
        if request.method not in ("GET", "HEAD") and said != "application/json":
            return JSONResponse({"detail": "json_required"}, status_code=415)
        return await call_next(request)

    @fake.get("/workshop/jobs/{job_id}/report")
    def report(job_id: str):
        return {
            "format": "alfred.job-report/1",
            "job": next(job for job in jobs if job["id"] == job_id),
            "stages_total": 2,
            "stages": [
                {
                    "stage": "heating",
                    "from": "2026-11-29T20:00:00+00:00",
                    "until": "2026-11-29T20:01:00+00:00",
                },
                {
                    "stage": "printing",
                    "from": "2026-11-29T20:01:00+00:00",
                    "until": "2026-11-29T20:20:00.400000+00:00",
                },
            ],
            "pictures": {"before": 0, "during": len(PICTURES), "after": 1, "unknown": 0},
            "recordings": {"segments": 1, "seconds": 1180.0, "cameras": {"garage:camera_1": {}}},
            "recordings_unread": None,
            "gaps": [],
        }

    @fake.get("/workshop/jobs/{job_id}/timeline")
    def timeline(job_id: str):
        during = [
            {
                "kind": "picture",
                "path": path,
                "source": "apothecary.pictures",
                "at": f"2026-11-29T20:0{n + 1}:00+00:00",
                "offset_seconds": 60.0 * (n + 1),
                "position": "during",
                "stage": "printing",
            }
            for n, path in enumerate(PICTURES)
        ]
        after = [
            {
                "kind": "picture",
                "path": "captures/after.jpg",
                "source": "apothecary.pictures",
                "at": "2026-11-29T20:25:00+00:00",
                "offset_seconds": 1500.0,
                "position": "after",
                "stage": None,
            }
        ]
        return {"job": job_id, "entries": after + during, "counts": {}, "notes": []}

    @fake.get("/healthz")
    def healthz():
        return {"ok": True}

    @fake.get("/workshop")
    def state():
        return {
            "configured": True,
            "hub": HUB,
            "problem": None,
            "reachable": True,
            "last_error": None,
            "following": held["following"],
            # A record of each job alfred watched, as alfred lists them.
            # A record of each job alfred watched, newest first, as alfred lists them.
            "jobs": jobs,
            "recordings_known": 2,
            "pictures_known": 30,
            "faults": 0,
        }

    @fake.get("/workshop/settings")
    def read():
        return {
            "hub": HUB,
            "poll": 2,
            "start": held["start"],
            "token": {"set": held["token"] is not None, "from": "kept" if held["token"] else None},
            "from": {"hub": "environment", "poll": "environment", "start": "default"},
            "problems": [],
            "listener": {"started": held["following"]},
        }

    @fake.put("/workshop/settings")
    async def keep(request: Request):
        changes = await request.json()
        heard.append(("settings", changes))
        held.update({k: v for k, v in changes.items() if k == "start"})
        return read()

    @fake.put("/workshop/token")
    async def token(request: Request):
        held["token"] = (await request.json())["token"]
        heard.append(("token", held["token"]))
        return read()

    @fake.post("/workshop/stop")
    def stop():
        held["following"] = False
        return state()

    @fake.post("/workshop/start")
    def start():
        held["following"] = True
        return state()

    return fake


# What a hub starts: each answers its ready path, and keeps what it is sent while it runs.
joe = a_joe([])
alfred = an_alfred([])
