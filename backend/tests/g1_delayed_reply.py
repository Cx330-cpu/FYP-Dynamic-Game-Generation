"""Test-only ASGI entry point for a completed response that reaches Godot late."""
import asyncio
import os

from fastapi.responses import JSONResponse

from app.main import app


@app.middleware("http")
async def delay_first_generation_poll(request, call_next):
    path = request.url.path
    if request.method == "POST" and path == "/v1/world/update" and os.environ.get("FYP_TEST_G1_BUDGET_REFUSAL") == "1":
        return JSONResponse({"error_code": "SESSION_BUDGET_EXHAUSTED"}, status_code=429)
    if os.environ.get("FYP_TEST_G1_FOLLOWUP_REFUSAL") == "1":
        if request.method == "POST" and path == "/v1/world/update":
            observation = (await request.json()).get("player_observation", {})
            if observation.get("action_type") == "quest_accepted" and not getattr(app.state, "budget_refused", False):
                app.state.budget_refused = True
                return JSONResponse({"error_code": "SESSION_BUDGET_EXHAUSTED"}, status_code=429)
        return await call_next(request)
    if os.environ.get("FYP_TEST_G1_DELAY_FOLLOWUP") == "1":
        followup = False
        if request.method == "POST" and path == "/v1/world/update":
            observation = (await request.json()).get("player_observation", {})
            followup = observation.get("action_type") != "opening_completed"
        response = await call_next(request)
        if followup:
            await asyncio.sleep(0.45)
        return response
    response = await call_next(request)
    if request.method == "GET" and path.startswith("/v1/world/update/") and "_g1_req_" in path:
        # Delay delivery only. The server can still finish and receive a
        # concurrent cancel or a new session while this response is in flight.
        await asyncio.sleep(10 if os.environ.get("FYP_TEST_G1_TIMEOUT") == "1" else 1.5)
    return response
