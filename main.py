"""LeadGen Agent Server — FastAPI app for Scribe + Dev agents."""
import os
import time
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

from agents.scribe import run_scribe
from agents.dev import run_dev
from lib.supabase import get_supabase

app = FastAPI(title="LeadGen Agent Server", version="1.0.0")

# Allow Vercel frontend to call us
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class DevRequest(BaseModel):
    path: str = "website"


@app.get("/health")
async def health():
    return {"status": "ok", "service": "leadgen-agent", "version": "1.0.0"}


@app.post("/agents/scribe/run/{lead_id}")
async def scribe_endpoint(lead_id: str):
    """Run Scribe agent on a lead — profiles the business."""
    start = time.time()
    try:
        result = await run_scribe(lead_id)
        duration_ms = int((time.time() - start) * 1000)
        result["duration_ms"] = duration_ms
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        # Log the error to pipeline_events
        try:
            sb = get_supabase()
            sb.table("pipeline_events").insert({
                "lead_id": lead_id,
                "agent": "scribe",
                "event_type": "error",
                "summary": f"Scribe failed for lead {lead_id}",
                "details": {"error": str(e)},
                "success": False,
                "error": str(e)
            }).execute()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail=f"Scribe failed: {str(e)}")


@app.post("/agents/dev/build/{lead_id}")
async def dev_endpoint(lead_id: str, body: DevRequest = DevRequest()):
    """Run Dev agent on a lead — generates website spec."""
    start = time.time()
    try:
        result = await run_dev(lead_id, body.path)
        duration_ms = int((time.time() - start) * 1000)
        result["duration_ms"] = duration_ms
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        try:
            sb = get_supabase()
            sb.table("pipeline_events").insert({
                "lead_id": lead_id,
                "agent": "dev",
                "event_type": "error",
                "summary": f"Dev failed for lead {lead_id}",
                "details": {"error": str(e)},
                "success": False,
                "error": str(e)
            }).execute()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail=f"Dev failed: {str(e)}")


@app.get("/pipeline/events")
async def get_pipeline_events(limit: int = 50):
    """Get recent pipeline events for monitoring."""
    sb = get_supabase()
    resp = (
        sb.table("pipeline_events")
        .select("*")
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    return {"events": resp.data}


@app.get("/leads/{lead_id}")
async def get_lead(lead_id: str):
    """Get a single lead with its profile and spec."""
    sb = get_supabase()
    lead = sb.table("leads").select("*").eq("id", lead_id).execute()
    if not lead.data:
        raise HTTPException(status_code=404, detail="Lead not found")

    profile = sb.table("business_profiles").select("*").eq("lead_id", lead_id).execute()
    spec = sb.table("specs").select("*").eq("lead_id", lead_id).order("created_at", desc=True).limit(1).execute()

    return {
        "lead": lead.data[0],
        "profile": profile.data[0] if profile.data else None,
        "spec": spec.data[0] if spec.data else None,
    }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
