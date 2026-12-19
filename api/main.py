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
from synthetic.generate import (make_r1, make_r2, make_r3,
                                make_r4_cabg, make_r4_cabg_preop, make_r4_cabg_postop)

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

DATA_FACTORIES = {"R1": make_r1, "R2": make_r2, "R3": make_r3, "R4": make_r4_cabg}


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
        "electrolyte_name":  item.electrolyte_name,
        "electrolyte_value": item.electrolyte_value,
        "electrolyte_unit":  item.electrolyte_unit,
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
        electrolyte_name=d.get("electrolyte_name"),
        electrolyte_value=d.get("electrolyte_value"),
        electrolyte_unit=d.get("electrolyte_unit"),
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
    from packs.r4_cabg import R4CABGPack
    pack = R4CABGPack()
    df = make_r4_cabg_preop()
    items = []
    for _, row in df.iterrows():
        if row.get("dialysis"):
            continue
        sched = row["surgery_scheduled_time"]
        sched_str = sched.strftime("%m/%d %H:%M") if pd.notna(sched) else "미정"
        items.append(PendingItem(
            patient_id=str(row["patient_id"]),
            pack_id=pack.pack_id,
            trigger_event=f"관상동맥우회술 수술 예정 · {sched_str}",
            trigger_time=sched,
            expected_test=pack.expected_test,
            window_hours=pack.window_hours,
            hours_elapsed=0.0,
            applied_rule="CABG: CPB 종료 후 24h 내 칼륨 측정 계획 — 부정맥 예방 모니터링",
        ))
    if ai and items:
        from agents.suggestion import SuggestionAgent
        items = SuggestionAgent().process(items[:limit])
    return {"items": [_item_to_dict(i) for i in items], "total": len(items)}


@app.get("/api/postop")
def get_postop(ai: bool = False, limit: int = 8):
    from packs.r4_cabg import R4CABGPack
    df = make_r4_cabg_postop()
    items = R4CABGPack().evaluate_postop(df)
    if ai and items:
        from agents.suggestion import SuggestionAgent
        from agents.routing import RoutingAgent
        items = SuggestionAgent().process(items[:limit])
        items = RoutingAgent().process(items)
    return {"items": [_item_to_dict(i) for i in items], "total": len(items)}
