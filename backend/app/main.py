import json
import logging
import os
import platform
import socket
import sys
import time
from datetime import datetime, timezone

import psutil
from fastapi import FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
logger = logging.getLogger("alchemy")

REQUESTS = Counter(
    "http_requests_total",
    "HTTP requests",
    ["method", "path", "status"],
)
DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "path"],
)
METRICS_SERVED = Counter(
    "alchemy_metrics_served_total",
    "Times the JSON metrics page was served",
    ["responding_web_server"],
)

app = FastAPI()


@app.middleware("http")
async def record_request(request: Request, call_next):
    started = time.perf_counter()
    # Assume failure: if the endpoint raises, this is what gets recorded.
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        duration = time.perf_counter() - started
        # Label with the route template, never the raw URL, so random URLs
        # cannot create unlimited time series.
        route = request.scope.get("route")
        template = getattr(route, "path", "unmatched")
        REQUESTS.labels(request.method, template, str(status)).inc()
        DURATION.labels(request.method, template).observe(duration)
        client = request.client.host if request.client else ""
        level = "ERROR" if status >= 500 else "INFO"
        logger.log(
            logging.getLevelName(level),
            json.dumps(
                {
                    "time": datetime.now(timezone.utc).isoformat(),
                    "level": level,
                    "method": request.method,
                    # The log keeps the real URL; only metric labels are grouped.
                    "path": request.url.path,
                    "status": status,
                    "duration": round(duration, 6),
                    "client": client,
                }
            ),
        )


@app.get("/health")
def health():
    return {"status": "ok"}


def _cpu_model() -> str:
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


@app.get("/metrics")
def metrics(request: Request):
    responding_web_server = request.headers.get("X-Responding-Web-Server", "unknown")
    METRICS_SERVED.labels(responding_web_server).inc()

    mem = psutil.virtual_memory()
    cpu_percent = psutil.cpu_percent(interval=0.1)

    return {
        "hostname": socket.gethostname(),
        "version": os.environ.get("ALCHEMY_VERSION", "unknown"),
        "os": platform.system(),
        "responding_web_server": responding_web_server,
        "memory": {
            "used": mem.used,
            "total": mem.total,
            "percent": mem.percent,
        },
        "cpu": {
            "model": _cpu_model(),
            "cores": psutil.cpu_count(logical=True) or 0,
            "percent": cpu_percent,
        },
    }


@app.get("/prometheus")
def prometheus():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)