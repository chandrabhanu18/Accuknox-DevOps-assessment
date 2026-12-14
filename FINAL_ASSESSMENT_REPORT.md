# Final Assessment Compliance Report

**Assessment Document:** `Accuknox-DevOps-Trainee-Practical-Assessment_2024(1).pdf`  
**Repository Workspace:** `c:\PYTHON CHANDRA\Accuknox`  
**Report Date:** 2026-12-14  
**Overall Assessment Status:** **Substantially Complete Locally — Pending GitHub Push & Remote CI/CD Execution** *(Do not claim 100% completion until pushed to a public GitHub repository and GitHub Actions CI/CD executes remotely.)*

---

## 1. Executive Summary & Completion Classification

### Mandatory Requirements Completed & Verified (`PS1-01` – `PS1-05`)
- **Wisecow Original Application Source Code (`PS1-01`):** Cloned `https://github.com/nyrahul/wisecow` and included `wisecow.sh` and `LICENSE` at repository root.
- **Dockerfile & Container Image (`PS1-02`, `PS1-03`):** Created `Dockerfile` (`ubuntu:24.04`, `bash`, `fortune-mod`, `fortunes-min`, `cowsay`, `netcat-openbsd`, `/usr/games` on `PATH`, non-root UID/GID `10001`), built `wisecow:local` / `ghcr.io/chandrabhanu18/wisecow:latest`, and verified live `HTTP/1.1 200` cowsay responses.
- **Kubernetes Deployment & Service Exposure (`PS1-04`, `PS1-05`):** Created `k8s/deployment.yaml` and `k8s/service.yaml`, deployed onto a live `rancher/k3s:v1.31.4-k3s1` Kubernetes cluster, verified `2/2` Pods `1/1 Running`, and verified HTTP accessibility on `wisecow-service` (`NodePort 30499`).

### Challenge Goals Completed & Verified (`PS1-CG-02`)
- **TLS Implementation (`PS1-CG-02`):** Created `k8s/ingress.yaml` and `k8s/generate-tls-cert.sh`, provisioned `wisecow-tls` Secret (`CN=wisecow.local`), deployed Ingress via Traefik on `k3s`, and verified HTTPS TLS responses (`HTTP/1.1 200 OK`) and X.509 certificate details via `curl` and `openssl s_client`.

### Challenge Goals Implemented Locally / Not Yet Executed Remotely (`PS1-CG-01`)
- **Continuous Deployment (`PS1-CG-01`):** Implemented `deploy-to-kubernetes` job in `.github/workflows/ci-cd.yml` (`kubectl apply`, `kubectl set image`, `kubectl rollout status`, gated on `vars.ENABLE_K8S_CD == 'true'` and `secrets.KUBECONFIG_B64`). Not yet executed against a live cluster from GitHub Actions.

### Mandatory Requirements Implemented Locally / Blocked on GitHub Push (`PS1-06`, `PS1-07`)
- **GitHub Actions CI Build & Push Workflow (`PS1-06`):** Implemented `test-scripts` and `build-and-push` jobs in `.github/workflows/ci-cd.yml` pushing to `ghcr.io/<owner>/wisecow` on commit. Not yet executed remotely on GitHub.
- **Public GitHub Repository Hosting (`PS1-07`, `CONF-01`):** User resolved conflicting PDF visibility requirements (`CONF-01`) in favor of **Public** repository visibility (per PDF *Access Control* section). Local `git` repository (`main`) is initialized and committed; no GitHub `origin` remote or `gh` CLI is authenticated in this environment, so `git push` remains pending user GitHub remote setup.

### Problem Statement 2 Objectives Completed & Verified (Objectives 1 & 4)
- **Objective 1 — System Health Monitoring Script (`PS2-1-01` – `PS2-1-07`):** Implemented pure-Python Linux monitor (`scripts/system_health_monitor.py`) tracking CPU, memory, disk space, and running processes with console & log-file alerts; verified via `6/6` unit tests and live execution on Ubuntu WSL2 (`Linux 6.18.58.1-microsoft-standard-WSL2`).
- **Objective 4 — Application Health Checker (`PS2-4-01` – `PS2-4-04`):** Implemented pure-Python HTTP health checker (`scripts/app_health_checker.py`) inspecting HTTP status codes, reporting `'up'` / `'down'`, and calculating uptime percentage; verified via `7/7` unit/integration tests plus live probes against both the Docker container and Kubernetes `NodePort` Service.

---

## 2. Requirement-by-Requirement Compliance Table

| Req ID | Original Assessment Requirement | Implementation Completed | Relevant File / Configuration | Testing Performed | Actual Verification Result | Evidence / Reference | Final Status | Remaining Limitations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **PS1-01** | Include Wisecow app from `nyrahul/wisecow`. | Cloned upstream repo and imported `wisecow.sh` (LF line endings) & `LICENSE`. | [wisecow.sh](file:///c:/PYTHON%20CHANDRA/Accuknox/wisecow.sh), [LICENSE](file:///c:/PYTHON%20CHANDRA/Accuknox/LICENSE) | Inspected files & EOL; ran inside container. | Upstream script runs unmodified in container and K8s. | `git -C tmp_wisecow` + container execution output. | `VERIFIED` | None. |
| **PS1-02** | Develop a `Dockerfile` for Wisecow. | Created `ubuntu:24.04` Dockerfile with `bash`, `fortune-mod`, `fortunes-min`, `cowsay`, `netcat-openbsd`, UID `10001`. | [Dockerfile](file:///c:/PYTHON%20CHANDRA/Accuknox/Dockerfile), [.dockerignore](file:///c:/PYTHON%20CHANDRA/Accuknox/.dockerignore) | Built image cleanly (`docker build`) after catching `fortunes-min` and UID `10001` requirements. | Build exited `0` (`0fc25f65...`). | Docker build output (`task-171`). | `VERIFIED` | None. |
| **PS1-03** | Build & verify Docker container image. | Built `wisecow:local` & `ghcr.io/chandrabhanu18/wisecow:latest`. | [Dockerfile](file:///c:/PYTHON%20CHANDRA/Accuknox/Dockerfile) | Ran container on `:14499`; probed via `curl` and `app_health_checker.py`. | `HTTP/1.1 200` cowsay output; `3/3` `'up'` (`100.00%` uptime). | `docker run` + `curl` + `app_health_checker.py` output. | `VERIFIED` | None. |
| **PS1-04** | Craft K8s manifests to deploy Wisecow. | Created `wisecow-deployment` (`replicas: 2`, UID `10001`, `httpGet` probes, resource limits). | [k8s/deployment.yaml](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/deployment.yaml) | Deployed to `rancher/k3s:v1.31.4-k3s1`; verified rollout & Pods. | `deployment "wisecow-deployment" successfully rolled out`; `2/2` Pods `1/1 Running` (`0` restarts). | `kubectl rollout status` & `kubectl get pods` output. | `VERIFIED` | Tested on local `k3s` container (temporary test cluster cleaned up afterward). |
| **PS1-05** | Expose Wisecow as a K8s Service. | Created `wisecow-service` (`NodePort 80:30499/TCP`). | [k8s/service.yaml](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/service.yaml) | Applied Service on `k3s`; probed `http://127.0.0.1:30499` with `curl` & `app_health_checker.py`. | `HTTP/1.1 200` cowsay output; `2/2` checks `'up'` (`100.00%` uptime). | `kubectl get svc` + `curl` + `app_health_checker.py` output. | `VERIFIED` | Same local `k3s` test scope as PS1-04. |
| **PS1-06** | GitHub Actions workflow to build & push Docker image on commit. | Created `.github/workflows/ci-cd.yml` with `test-scripts` and `build-and-push` (`ghcr.io`). | [.github/workflows/ci-cd.yml](file:///c:/PYTHON%20CHANDRA/Accuknox/.github/workflows/ci-cd.yml) | Reviewed workflow triggers, permissions, tags, and local `unittest` command used by CI. | Local CI test step (`unittest`) passed `13/13`; workflow itself not yet run on GitHub. | Local file + local `unittest` run (`task-193`). | `IMPLEMENTED` | Cannot trigger GitHub Actions or push to GHCR until local repo is pushed to GitHub. |
| **PS1-07** | Host all expected artifacts in GitHub repository. | Initialized local `git` repo (`main`), committed all required files; `CONF-01` confirmed as `Public`. | All repo files | Checked `git status` & file list. | All artifacts present locally and tracked in git. | `git status` / `git log`. | `IN PROGRESS` | Requires user to create/connect public GitHub remote and run `git push -u origin main`. |
| **PS1-CG-01** | **[Challenge Goal]** Continuous Deployment to K8s on successful build. | Added `deploy-to-kubernetes` job in `.github/workflows/ci-cd.yml`. | [.github/workflows/ci-cd.yml](file:///c:/PYTHON%20CHANDRA/Accuknox/.github/workflows/ci-cd.yml) | Static configuration review; individual `kubectl apply` / `rollout status` commands tested locally on `k3s`. | Not executed end-to-end from GitHub Actions runner. | Workflow YAML + local `kubectl` rollout output. | `IMPLEMENTED` | Requires GitHub push + reachable K8s cluster (`KUBECONFIG_B64` + `ENABLE_K8S_CD=true`). |
| **PS1-CG-02** | **[Challenge Goal]** Support secure TLS communication. | Created `k8s/ingress.yaml` (`wisecow-tls` Secret) and `k8s/generate-tls-cert.sh`. | [k8s/ingress.yaml](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/ingress.yaml), [k8s/generate-tls-cert.sh](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/generate-tls-cert.sh) | Generated TLS cert/Secret; deployed Ingress on `k3s` Traefik; tested HTTPS `:8443` & `openssl s_client`. | `HTTP/1.1 200 OK` over HTTPS; cert verified `CN=wisecow.local`. | `curl -k --resolve ...` + `openssl s_client` output. | `VERIFIED` | Uses self-signed TLS cert (`wisecow.local`); production requires CA-signed / cert-manager cert. |
| **PS2-1-01..07** | **[PS2 Objective 1]** Linux System Health Monitoring Script (CPU, Memory, Disk, Processes, Alerts). | Implemented `scripts/system_health_monitor.py` & `tests/test_system_health_monitor.py`. | [scripts/system_health_monitor.py](file:///c:/PYTHON%20CHANDRA/Accuknox/scripts/system_health_monitor.py), [tests/test_system_health_monitor.py](file:///c:/PYTHON%20CHANDRA/Accuknox/tests/test_system_health_monitor.py) | Ran `6/6` unit tests (normal, all-threshold alert, JSON, missing/malformed `/proc`, bad disk path) + live Ubuntu WSL2 normal & threshold-breach runs. | `6/6` unit tests passed; live Linux run logged normal snapshot (`exit 0`) and all 4 `ALERT:` lines (`exit 1`). | `unittest` output (`task-193`) + Ubuntu WSL2 live execution output. | `VERIFIED` | Targets Linux `/proc`; non-Linux hosts gracefully fail with error code `2` unless `--proc-dir` is supplied. |
| **PS2-4-01..04** | **[PS2 Objective 4]** Application Health Checker (HTTP status codes, `'up'`/`'down'`, uptime). | Implemented `scripts/app_health_checker.py` & `tests/test_app_health_checker.py`. | [scripts/app_health_checker.py](file:///c:/PYTHON%20CHANDRA/Accuknox/scripts/app_health_checker.py), [tests/test_app_health_checker.py](file:///c:/PYTHON%20CHANDRA/Accuknox/tests/test_app_health_checker.py) | Ran `7/7` tests (`200`, `404`, `503`, Wisecow raw `HTTP/1.1 200`, closed port, timeout, invalid URL, multi-check uptime) + live Docker & `k3s` probes. | `7/7` tests passed; live Docker (`3/3` `'up'`) and `k3s` Service (`2/2` `'up'`) passed. | `unittest` output (`task-193`) + live Docker & `k3s` outputs. | `VERIFIED` | None. |
| **CONF-01** | Resolve PDF conflict: `private` (Expected Artifacts) vs `public` (Access Control). | Recorded conflict and confirmed with user prior to submission. | [ASSESSMENT_TRACKER.md](file:///c:/PYTHON%20CHANDRA/Accuknox/ASSESSMENT_TRACKER.md) | User confirmation via `ask_question`. | User confirmed **Public repository**. | User response recorded in `ASSESSMENT_TRACKER.md`. | `VERIFIED` | None. |

---

## 3. Issues Discovered & Resolved During Testing

1. **Missing Fortune Database in Container (`Dockerfile`):** Using `--no-install-recommends` with `fortune-mod` omitted `fortunes-min`, causing `fortune` to output `No fortunes found` and `cowsay` to block on stdin. Fixed by adding `fortunes-min` to `Dockerfile`.
2. **Non-Root UID Mismatch in Kubernetes (`Dockerfile` vs `k8s/deployment.yaml`):** `ubuntu:24.04` reserves UID `1000` for `ubuntu`, so `useradd` assigned UID `1001` to `wisecow`, causing `mkfifo: cannot create fifo 'response': Permission denied` when Kubernetes forced `runAsUser: 1000`. Fixed by pinning UID/GID `10001` in both `Dockerfile` and `k8s/deployment.yaml`.
3. **Logger File Descriptor Cleanup on Windows (`PS2` scripts):** `configure_logger()` cleared handlers without closing them, causing `ResourceWarning` / `PermissionError` in Windows temp cleanup. Fixed by adding `_close_logger_handlers()` and closing `HTTPError` objects cleanly (`exc.close()`).

---

## 4. Remaining Steps for Final GitHub Submission

1. Create a **public** GitHub repository (per confirmed `CONF-01`) under your GitHub account.
2. Push the committed `main` branch:
   ```bash
   git remote add origin https://github.com/<your-username>/<your-repo>.git
   git push -u origin main
   ```
3. Verify the **Wisecow CI/CD Pipeline** run in the GitHub **Actions** tab (`test-scripts` and `build-and-push` to `ghcr.io/<your-username>/wisecow`).
4. *(Optional for Challenge Goal CD)* Set repository variable `ENABLE_K8S_CD=true` and secret `KUBECONFIG_B64` pointing to a reachable Kubernetes cluster to trigger `deploy-to-kubernetes`.
