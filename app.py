"""Loopback web interface to the classroom lab."""
import json
import os
from functools import lru_cache
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.trustedhost import TrustedHostMiddleware

import sigstore_lab
from lab import ASSETS, Lab, MAX_UPLOAD

BASE = Path(__file__).resolve().parent
app = FastAPI(title="Software Trust & Integrity Verification Lab", docs_url=None, redoc_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1","localhost","testserver"])
app.mount("/static", StaticFiles(directory=BASE / "static", check_dir=False), name="static")
templates = Jinja2Templates(directory=BASE / "templates")
signing = Lock()

@lru_cache
def get_lab():
    return Lab(Path(os.environ.get("LAB_DATA_DIR", BASE / ".lab")))

@app.middleware("http")
async def local_requests(request: Request, call_next):
    if request.method == "POST":
        origin = request.headers.get("origin")
        if (origin and urlsplit(origin).netloc != request.headers.get("host")) or request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail":"Use the local lab page to perform this action."},403)
        if request.url.path == "/api/upload":
            # Count the entire multipart request before handing it to the parser.
            size = 0
            chunks = []
            async for chunk in request.stream():
                size += len(chunk)
                if size > MAX_UPLOAD + 65536:
                    return JSONResponse({"detail":"Upload exceeds 2 MiB plus form overhead."},413)
                chunks.append(chunk)
            request._body = b"".join(chunks)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    return response

@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(request=request,name="index.html",context={})

@app.get("/api/state")
def state():
    return get_lab().state()

@app.post("/api/scenarios/{scenario_id}")
def scenario(scenario_id: str):
    try:
        return get_lab().scenario(scenario_id)
    except KeyError:
        raise HTTPException(404,"Unknown scenario.")

@app.post("/api/verify")
def verify():
    return get_lab().verify()

@app.post("/api/reset")
def reset():
    return get_lab().reset()

@app.get("/download/{item}")
def download(item: str):
    try:
        name,data = get_lab().download(item)
    except KeyError:
        raise HTTPException(404,"This download is unavailable.")
    return Response(data,media_type="application/octet-stream",headers={"Content-Disposition":f'attachment; filename="{name}"'})

@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    try:
        data = await file.read(MAX_UPLOAD + 1)
        if len(data)>MAX_UPLOAD:
            raise HTTPException(413,"File exceeds 2 MiB.")
        return await run_in_threadpool(get_lab().upload,data,file.filename or "upload")
    except ValueError as exc:
        raise HTTPException(400,str(exc))
    finally:
        await file.close()

@app.post("/api/live-sign")
def live_sign():
    if not signing.acquire(blocking=False):
        raise HTTPException(409,"Another signing session is active.")
    try:
        data = (ASSETS / "releases/2.0/hello.py").read_bytes()
        bundle = sigstore_lab.sign_live(data)
        report = sigstore_lab.verify(data,bundle,live=True)
        if report["status"] != "pass":
            raise HTTPException(422,report.get("explanation","Live verification failed."))
        return dict(detail="Release 2.0 signed and verified.",evidence=report["evidence"],bundle=json.loads(bundle))
    except RuntimeError as exc:
        raise HTTPException(503,str(exc))
    finally:
        signing.release()
