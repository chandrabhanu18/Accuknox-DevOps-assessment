# AccuKnox DevOps Trainee Practical Assessment

Implementation and verification repository for the **AccuKnox DevOps Trainee Practical Assessment**.

## Repository Structure

```text
.
├── .github/
│   └── workflows/
│       └── ci-cd.yml                  # Automated CI (build & push) + CD challenge goal
├── k8s/
│   ├── deployment.yaml                # Kubernetes Deployment for Wisecow
│   ├── service.yaml                   # Kubernetes NodePort Service exposing port 4499
│   ├── ingress.yaml                   # TLS-enabled NGINX Ingress (Challenge Goal)
│   └── generate-tls-cert.sh           # Helper to generate self-signed kubernetes.io/tls Secret
├── scripts/
│   ├── system_health_monitor.py       # Problem Statement 2, Objective 1 (Linux health monitor)
│   └── app_health_checker.py          # Problem Statement 2, Objective 4 (HTTP health checker)
├── tests/
│   ├── test_system_health_monitor.py  # Unit & threshold/error tests for system monitor
│   └── test_app_health_checker.py     # Unit & HTTP integration tests for app checker
├── Dockerfile                         # Container image definition for Wisecow
├── .dockerignore
├── .gitattributes
├── LICENSE                            # Upstream Wisecow license
├── wisecow.sh                         # Original Wisecow application (from nyrahul/wisecow)
├── ASSESSMENT_TRACKER.md              # Requirement-by-requirement PDF compliance tracker
└── README.md                          # Project documentation
```

---

## Problem Statement 1: Containerisation & Deployment of Wisecow on Kubernetes

### 1. Dockerization

Build and run the Wisecow container locally:

```bash
docker build -t wisecow:local .
docker run -d --name wisecow -p 4499:4499 wisecow:local
curl -i http://localhost:4499
```

### 2. Kubernetes Deployment & Service

Apply the Deployment and Service manifests:

```bash
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl get pods,svc -l app=wisecow
```

### 3. Secure TLS Communication (Challenge Goal)

Create the TLS Secret (`wisecow-tls`) and apply the TLS Ingress:

```bash
chmod +x k8s/generate-tls-cert.sh
./k8s/generate-tls-cert.sh default wisecow-tls wisecow.local
kubectl apply -f k8s/ingress.yaml
```

Test TLS termination (with an NGINX Ingress Controller):

```bash
curl -vk --resolve wisecow.local:443:127.0.0.1 https://wisecow.local
```

### 4. GitHub Actions CI/CD Pipeline

The workflow at [`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml) runs on every push/pull request to `main`/`master`:
1. **`test-scripts`**: Executes the Problem Statement 2 Python test suite (`python3 -m unittest discover -s tests -v`).
2. **`build-and-push`** *(Mandatory CI)*: Builds the `Dockerfile` and pushes tagged images (`sha-<short_sha>` and `latest`) to GitHub Container Registry (`ghcr.io/<owner>/wisecow`) on every commit to `main`/`master`.
3. **`deploy-to-kubernetes`** *(Continuous Deployment Challenge Goal)*: When repository variable `ENABLE_K8S_CD` is set to `true` and secret `KUBECONFIG_B64` (base64-encoded kubeconfig) is configured, applies `k8s/*.yaml`, updates the deployment image to the newly built SHA tag, and verifies `kubectl rollout status`.

---

## Problem Statement 2: Automation Scripts (Objectives 1 & 4)

### Objective 1: Linux System Health Monitoring Script

Monitors Linux CPU usage, memory usage, disk space usage, and running processes via `/proc` and filesystem statistics, emitting console and log-file alerts when thresholds are exceeded:

```bash
python3 scripts/system_health_monitor.py \
  --cpu-threshold 80 \
  --memory-threshold 80 \
  --disk-threshold 80 \
  --process-threshold 300 \
  --log-file system_health_monitor.log
```

Exit codes: `0` (healthy), `1` (threshold alert triggered), `2` (metric collection/runtime error).

### Objective 4: Application Health Checker

Checks application uptime and HTTP status codes, explicitly reporting `'up'` or `'down'`:

```bash
python3 scripts/app_health_checker.py http://localhost:4499 --count 3 --interval 2 --log-file app_health.log
```

Exit codes: `0` (all checks `'up'`), `1` (application `'down'`), `2` (invalid arguments/URL).

### Running Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## Assessment Compliance Note

See [ASSESSMENT_TRACKER.md](ASSESSMENT_TRACKER.md) for full requirement-by-requirement tracking, including the unresolved PDF repository visibility conflict (`CONF-01`: `Expected Artifacts` specifies a private repository while `Access Control` specifies a public repository).
