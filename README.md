# Task Manager API — DevOps project

REST API (FastAPI) with CI/CD, Docker, Kubernetes, observability and security scans.

## Architecture
```mermaid
flowchart LR
  Dev -->|Pull Request| GH[GitHub Actions]
  GH -->|test, SAST, DAST| IMG[(ghcr.io image)]
  IMG --> K8S[kind cluster]
  Client --> API[FastAPI]
  API -->|OTLP traces| Jaeger
  Prometheus -->|scrapes /metrics| API
  Grafana --> Prometheus
```

## Prerequisites
Git, Python 3.12+, Docker Desktop, kind, kubectl.

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -v
uvicorn app.main:app --reload    # docs: http://localhost:8000/docs
```

## Docker
```bash
docker build -t taskapi:local .
docker run --rm -p 8000:8000 taskapi:local
```
Published image: `docker pull ghcr.io/nourbentaher/devops-taskapi:latest`

## Docker Compose (full observability stack)
```bash
docker compose up --build -d
bash scripts/traffic.sh
docker compose logs api          # structured JSON logs
```
| Service | URL |
|---|---|
| API (Swagger) | http://localhost:8000/docs |
| Metrics | http://localhost:8000/metrics |
| Prometheus | http://localhost:9090 |
| Grafana (dashboard "Task API") | http://localhost:3000 |
| Jaeger (traces) | http://localhost:16686 |

## Kubernetes (kind)
```bash
docker compose down
kind create cluster --name devops
docker build -t taskapi:local .
kind load docker-image taskapi:local --name devops
kubectl apply -f k8s/
kubectl rollout status deployment/taskapi
kubectl port-forward service/taskapi 8000:80
# in another terminal
kubectl port-forward service/jaeger 16686:16686
```

## API examples (bash; on Windows use Git Bash)
```bash
curl -X POST localhost:8000/tasks -H 'Content-Type: application/json' -d '{"title":"Learn DevOps"}'
curl localhost:8000/tasks
curl localhost:8000/tasks/<id>
curl -X PUT localhost:8000/tasks/<id> -H 'Content-Type: application/json' -d '{"title":"Learn DevOps","done":true}'
curl -X DELETE localhost:8000/tasks/<id>
curl localhost:8000/health
```

## CI/CD (`.github/workflows/ci-cd.yml`)
1. `test`: pytest
2. `sast`: Bandit (code) and pip-audit (dependencies)
3. `build-dast-publish`: Docker build, OWASP ZAP API scan, push to ghcr.io (main only)
4. `deploy`: ephemeral kind cluster, rollout and smoke test (main only)

Reports are downloadable as workflow artifacts (`sast-report`, `dast-report`).

## Known limitations
Data is kept in memory (lost on restart, one replica). No authentication.
