"""FastAPI 백엔드 — 아차 플러그인"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pandas as pd
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from packs import REGISTRY
from packs.base import PendingItem
from synthetic.generate import make_r1, make_r2, make_r3

app = FastAPI(title="아차 API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_FACTORIES = {"R1": make_r1, "R2": make_r2, "R3": make_r3}


def _item_to_dict(item: PendingItem) -> dict:
    return {
        "patient_id": item.patient_id,
        "pack_id": item.pack_id,
        "trigger_event": item.trigger_event,
        "trigger_time": item.trigger_time.isoformat() if pd.notna(item.trigger_time) else None,
        "expected_test": item.expected_test,
        "window_hours": item.window_hours,
        "hours_elapsed": round(item.hours_elapsed, 1),
        "applied_rule": item.applied_rule,
        "status": item.status,
        "suggestion": item.suggestion,
        "suggestion_text": item.suggestion_text,
        "request_draft": item.request_draft,
        "needs_consult": item.needs_consult,
        "consult_dept": item.consult_dept,
        "routing_reason": item.routing_reason,
    }


def _dict_to_item(d: dict) -> PendingItem:
    return PendingItem(
        patient_id=d["patient_id"],
        pack_id=d["pack_id"],
        trigger_event=d["trigger_event"],
        trigger_time=pd.Timestamp(d["trigger_time"]) if d.get("trigger_time") else pd.Timestamp.now(),
        expected_test=d["expected_test"],
        window_hours=d["window_hours"],
        hours_elapsed=d["hours_elapsed"],
        applied_rule=d["applied_rule"],
        suggestion_text=d.get("suggestion_text"),
        request_draft=d.get("request_draft"),
    )


@app.get("/api/pending")
def get_pending(packs: str = Query(default="R1,R2,R3")):
    pack_ids = [p.strip() for p in packs.split(",") if p.strip() in REGISTRY]
    result = []
    for pack_id in pack_ids:
        pack = REGISTRY[pack_id]()
        df = DATA_FACTORIES[pack_id]()
        result.extend([_item_to_dict(i) for i in pack.evaluate(df)])
    return {"items": result, "total": len(result)}


@app.get("/api/rate")
def get_rate(packs: str = Query(default="R1,R2,R3")):
    pack_ids = [p.strip() for p in packs.split(",") if p.strip() in REGISTRY]
    return {"rates": [
        REGISTRY[pid]().compute_rate(DATA_FACTORIES[pid]())
        for pid in pack_ids
    ]}


@app.post("/api/suggest")
def suggest(body: dict):
    from agents.suggestion import SuggestionAgent
    api_key = body.get("api_key") or os.environ.get("ANTHROPIC_API_KEY")
    items = [_dict_to_item(d) for d in body.get("items", [])]
    processed = SuggestionAgent(api_key=api_key).process(items)
    return {"items": [_item_to_dict(i) for i in processed]}


@app.post("/api/route")
def route(body: dict):
    from agents.routing import RoutingAgent
    api_key = body.get("api_key") or os.environ.get("ANTHROPIC_API_KEY")
    items = [_dict_to_item(d) for d in body.get("items", [])]
    processed = RoutingAgent(api_key=api_key).process(items)
    return {"items": [_item_to_dict(i) for i in processed]}
