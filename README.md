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
│   ├── traefik-values.yaml            # Official Traefik Helm chart v43.3.0 local values
│   ├── ingress.yaml                   # TLS-enabled Traefik Ingress (Challenge Goal)
│   └── generate-tls-cert.sh           # Helper to generate self-signed kubernetes.io/tls Secret
├── scripts/
│   ├── system_health_monitor.py       # Problem Statement 2, Objective 1 (Additional: Linux health monitor)
│   ├── automated_backup.py            # Problem Statement 2, Objective 2 (Selected: Automated backup)
│   ├── log_file_analyzer.py           # Problem Statement 2, Objective 3 (Selected: Log analyzer)
│   └── app_health_checker.py          # Problem Statement 2, Objective 4 (Additional: HTTP health checker)
├── tests/
│   ├── test_system_health_monitor.py  # Unit & threshold/error tests for system monitor
│   ├── test_automated_backup.py       # Unit & archive/remote command tests for backup script
│   ├── test_log_file_analyzer.py      # Unit & parsing/summary tests for log analyzer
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

### 3. Secure TLS Communication with Traefik Ingress (Challenge Goal)

Install Traefik (`v3.8.2` via official Helm chart `v43.3.0`) on Docker Desktop Kubernetes, create the self-signed TLS Secret (`wisecow-tls`), and apply the Traefik Ingress:

```bash
helm repo add traefik https://traefik.github.io/charts
helm repo update
helm install traefik traefik/traefik --namespace traefik --create-namespace --version 43.3.0 -f k8s/traefik-values.yaml

chmod +x k8s/generate-tls-cert.sh
./k8s/generate-tls-cert.sh default wisecow-tls wisecow.local
kubectl apply -f k8s/ingress.yaml
```

Test HTTP-to-HTTPS redirect and TLS termination locally (without editing the Windows `hosts` file):

```bash
curl -sSI --resolve wisecow.local:80:127.0.0.1 http://wisecow.local
curl -vk --resolve wisecow.local:443:127.0.0.1 https://wisecow.local
```

> **Note:** `wisecow-tls` uses a self-signed certificate for local testing (`SAN=DNS:wisecow.local,DNS:localhost,IP:127.0.0.1`). Browsers will display a self-signed certificate warning locally; production deployments should use a publicly trusted CA certificate (e.g., via `cert-manager` + Let's Encrypt).

### 4. GitHub Actions CI/CD Pipeline

The workflow at [`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml) runs on every push/pull request to `main`/`master`:
1. **`test-scripts`**: Executes the Problem Statement 2 Python test suite (`python3 -m unittest discover -s tests -v`).
2. **`build-and-push`** *(Mandatory CI)*: Builds the `Dockerfile` and pushes tagged images (`sha-<short_sha>` and `latest`) to GitHub Container Registry (`ghcr.io/<owner>/wisecow`) on every commit to `main`/`master`.
3. **`deploy-to-kubernetes`** *(Continuous Deployment Challenge Goal)*: When repository variable `ENABLE_K8S_CD` is set to `true` (with either `KUBECONFIG_B64` secret for a cloud cluster or `CD_RUNNER=self-hosted` for a local cluster runner), ensures the `wisecow-tls` Secret exists, applies `k8s/*.yaml`, updates the deployment image to the newly built SHA tag, and verifies `kubectl rollout status`.

---

## Problem Statement 2: Automation Scripts

Selected Objectives: **Objective 2 (Automated Backup Solution)** and **Objective 3 (Log File Analyzer)**.  
Additional Implemented Scripts: **Objective 1 (System Health Monitoring Script)** and **Objective 4 (Application Health Checker)**.

### Selected Objective 2: Automated Backup Solution

Archives a directory (`.tar.gz` with SHA-256 checksum) and transfers it using one of four `--target-type` modes:
- `ssh` *(default)*: Transfers via `scp` over SSH.
- `rsync`: Transfers via `rsync` over SSH.
- `s3`: Uploads via `aws s3 cp` (AWS CLI required).
- `local`: Copies the archive to a local destination directory.

Example SSH/SCP backup:

```bash
python3 scripts/automated_backup.py /path/to/source_dir backupuser@backup-host.example.com:/var/backups \
  --target-type ssh \
  --ssh-port 22 \
  --ssh-key ~/.ssh/backup_key \
  --report-file backup_report.log
```

Example `rsync` backup:

```bash
python3 scripts/automated_backup.py /path/to/source_dir backupuser@backup-host.example.com:/var/backups/ \
  --target-type rsync \
  --ssh-port 22 \
  --ssh-key ~/.ssh/backup_key \
  --report-file backup_report.log
```

- **SSH Key Authentication:** Both `ssh` and `rsync` modes invoke SSH with `-o BatchMode=yes`, so interactive password prompts and unknown-host prompts are disabled. Configure key-based authentication (`--ssh-key` or an active SSH agent) and ensure the remote server's public host key is present in `~/.ssh/known_hosts`.
- **Reporting & Exit Codes:** Writes timestamped `Backup SUCCESS` or `Backup FAILURE` details (including file count, archive size, SHA-256 checksum, duration, and error output) to stdout and `--report-file` (or structured JSON with `--json`). Exit codes: `0` (`SUCCESS`), `1` (`FAILURE`), `2` (report file or CLI argument error).
- **Verification Scope:** Actual `ssh` (`scp`) and `rsync` transfers, remote SHA-256/extracted content verification, and failure-handling scenarios were verified end-to-end against a local Ubuntu WSL2 SSH test server (`s3` was tested via unit-test mocks only, not a live AWS S3 bucket).

### Selected Objective 3: Web Server Log File Analyzer

Parses Apache/Nginx access logs for HTTP 404 counts, top requested pages, top client IPs, HTTP status distribution, and bytes transferred:

```bash
python3 scripts/log_file_analyzer.py /var/log/nginx/access.log --top 5 --output summary.txt
```

### Additional Implemented Script — Objective 1: Linux System Health Monitoring Script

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

### Additional Implemented Script — Objective 4: Application Health Checker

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

See [ASSESSMENT_TRACKER.md](ASSESSMENT_TRACKER.md) for full requirement-by-requirement tracking, including resolution of the PDF repository visibility conflict (`CONF-01`: confirmed Public per *Access Control*, whereas *Expected Artifacts* mentions private).
