"""Task Manager REST API with metrics, structured logs, tracing and security headers."""
import time
import uuid

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from opentelemetry import propagate, trace
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

from app.observability import log, setup_tracing

setup_tracing()
tracer = trace.get_tracer("taskapi")
app = FastAPI(title="Task Manager API", version="1.0.0")

REQUESTS = Counter("http_requests_total", "HTTP requests", ["method", "path", "status"])
LATENCY = Histogram("http_request_duration_seconds", "Response time", ["method", "path"])
HEADERS = {"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store",
           "Cross-Origin-Resource-Policy": "same-origin"}


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    done: bool = False


class Task(TaskIn):
    id: str


tasks: dict[str, Task] = {}


@app.middleware("http")
async def observe(request: Request, call_next):
    start = time.perf_counter()
    parent = propagate.extract(request.headers)
    with tracer.start_as_current_span(request.method, context=parent) as span:
        try:
            response = await call_next(request)
        except Exception as exc:
            log.exception("unhandled_error", extra={"error": type(exc).__name__})
            response = JSONResponse({"detail": "Internal Server Error"}, status_code=500)
        duration = time.perf_counter() - start
        route = request.scope.get("route")
        path = route.path if route else "unmatched"  # template keeps cardinality low
        status = response.status_code
        span.update_name(f"{request.method} {path}")
        span.set_attributes({"http.request.method": request.method, "http.route": path,
                             "http.response.status_code": status})
        REQUESTS.labels(request.method, path, status).inc()
        LATENCY.labels(request.method, path).observe(duration)
        log.info("request", extra={"method": request.method, "path": request.url.path,
                                   "status": status, "duration_ms": round(duration * 1000, 2)})
        response.headers.update(HEADERS)
        response.headers["X-Trace-Id"] = format(span.get_span_context().trace_id, "032x")
        return response


def find(task_id: str) -> Task:
    if task_id not in tasks:
        log.warning("task_not_found", extra={"task_id": task_id})
        raise HTTPException(404, "Task not found")
    return tasks[task_id]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/tasks")
def list_tasks() -> list[Task]:
    return list(tasks.values())


@app.post("/tasks", status_code=201)
def create_task(data: TaskIn) -> Task:
    with tracer.start_as_current_span("store.save"):
        task = Task(id=str(uuid.uuid4()), **data.model_dump())
        tasks[task.id] = task
    return task


@app.get("/tasks/{task_id}", responses={404: {"description": "Not found"}})
def get_task(task_id: str) -> Task:
    return find(task_id)


@app.put("/tasks/{task_id}", responses={404: {"description": "Not found"}})
def update_task(task_id: str, data: TaskIn) -> Task:
    find(task_id)
    tasks[task_id] = Task(id=task_id, **data.model_dump())
    return tasks[task_id]


@app.delete("/tasks/{task_id}", status_code=204, responses={404: {"description": "Not found"}})
def delete_task(task_id: str):
    find(task_id)
    del tasks[task_id]
