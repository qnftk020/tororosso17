"""FastAPI 백엔드 — 아차 플러그인"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))

import pandas as pd
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from packs import REGISTRY
from packs.base import PendingItem
from synthetic.generate import make_r1, make_r2, make_r3, make_r3_preop, make_r3_postop
from packs.r3_potassium import POTASSIUM_DRUGS

app = FastAPI(title="아차 API")

_ROOT = os.path.dirname(os.path.dirname(__file__))

@app.get("/")
def serve_emr():
    return FileResponse(os.path.join(_ROOT, "emr.html"))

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
        "action_tag": item.action_tag.value,
        "suggestion": item.suggestion,
        "suggestion_text": item.suggestion_text,
        "request_draft": item.request_draft,
        "potassium_value": item.potassium_value,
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
        potassium_value=d.get("potassium_value"),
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
    items = [_dict_to_item(d) for d in body.get("items", [])]
    processed = SuggestionAgent().process(items)
    return {"items": [_item_to_dict(i) for i in processed]}


@app.post("/api/route")
def route(body: dict):
    from agents.routing import RoutingAgent
    items = [_dict_to_item(d) for d in body.get("items", [])]
    processed = RoutingAgent().process(items)
    return {"items": [_item_to_dict(i) for i in processed]}


@app.get("/api/preop")
def get_preop(ai: bool = False, limit: int = 8):
    df = make_r3_preop()
    items = []
    for _, row in df.iterrows():
        pre_med = row.get("pre_med")
        if not pre_med or str(pre_med).lower() not in POTASSIUM_DRUGS:
            continue
        if row.get("dialysis"):
            continue
        priority = (row.get("age", 0) >= 65) or (row.get("asa_class", 0) >= 3)
        rule_note = "65세 이상 또는 ASA 3+ — 수술 후 칼륨 체크 필요" if priority else "칼륨 영향 약물 복용 중"
        sched = row["surgery_scheduled_time"]
        sched_str = sched.strftime("%m/%d %H:%M") if pd.notna(sched) else "미정"
        items.append(PendingItem(
            patient_id=str(row["patient_id"]),
            pack_id="R3",
            trigger_event=f"{pre_med} 복용 중 · 수술 예정 {sched_str} ({row.get('surgery_type', '')})",
            trigger_time=sched,
            expected_test="칼륨",
            window_hours=72,
            hours_elapsed=0.0,
            applied_rule=rule_note,
        ))
    if ai and items:
        from agents.suggestion import SuggestionAgent
        items = SuggestionAgent().process(items[:limit])
    return {"items": [_item_to_dict(i) for i in items], "total": len(items)}


@app.get("/api/postop")
def get_postop(ai: bool = False, limit: int = 8):
    from packs.r3_potassium import R3PotassiumPack
    df = make_r3_postop()
    items = R3PotassiumPack().evaluate_postop(df)
    if ai and items:
        from agents.suggestion import SuggestionAgent
        from agents.routing import RoutingAgent
        items = SuggestionAgent().process(items[:limit])
        items = RoutingAgent().process(items)
    return {"items": [_item_to_dict(i) for i in items], "total": len(items)}
