# AccuKnox DevOps Trainee Practical Assessment — Requirement Tracker

**Primary Source of Truth:** `Accuknox-DevOps-Trainee-Practical-Assessment_2024(1).pdf` (Pages 1–3)  
**Workspace:** `c:\PYTHON CHANDRA\Accuknox`  
**Selected Problem Statement 2 Objectives:** Objective 2 (Automated Backup Solution) & Objective 3 (Log File Analyzer)  
**Additional Implemented PS2 Scripts:** Objective 1 (System Health Monitoring Script) & Objective 4 (Application Health Checker)  

---

## Status Legend

- `PASS` — Requirement implemented, executed, and verified with direct evidence matching PDF requirements.
- `PARTIAL` — Partially implemented/verified (e.g., local-only TLS cert, or CD workflow implemented but skipped/not completed on cloud cluster).
- `FAIL` — Implementation or verification failed.
- `NOT TESTED` — Implemented or planned, not yet executed/tested.
- `NOT COMPLETED` / `SKIPPED` — Intentionally omitted or bypassed (e.g., rejected `ingress-nginx` or deferred Cloud GKE/CD).

---

## Assessment Conflict Clarification (Resolved by User)

| Conflict ID | PDF Section A | PDF Section B | Conflict Description | Status | Resolution |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **CONF-01** | **Expected Artifacts** (Page 1): *"A private GitHub repository containing..."* | **Access Control** (Page 2): *"The GitHub repository should be set to public."* | The PDF contains contradictory instructions regarding whether the deliverable GitHub repository must be **private** or **public**. (Note: Upstream `nyrahul/wisecow` README also mentions private + collaborator `nyrahul`.) | `PASS` (User Confirmed) | User confirmed **Public repository** (per PDF *Access Control* section) as the intended visibility for submission. |

---

## Problem Statement 1: Containerisation and Deployment of Wisecow Application on Kubernetes

### Mandatory Requirements

| Req ID | Exact Assessment Requirement | Category | Implementation Status | Related Source Files | Testing Status | Evidence / Verification Details | Pending Actions |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **PS1-01** | Obtain and include complete Wisecow original application source code from `https://github.com/nyrahul/wisecow`. | Source Code | `PASS` | [wisecow.sh](file:///c:/PYTHON%20CHANDRA/Accuknox/wisecow.sh), [LICENSE](file:///c:/PYTHON%20CHANDRA/Accuknox/LICENSE) | PASS | Cloned `https://github.com/nyrahul/wisecow`; imported `wisecow.sh` (LF line endings) and `LICENSE` into repo root and initialized `git` (`main` branch). | — |
| **PS1-02** | Develop a `Dockerfile` for creating a container image of the Wisecow application. | Dockerization | `PASS` | [Dockerfile](file:///c:/PYTHON%20CHANDRA/Accuknox/Dockerfile), [.dockerignore](file:///c:/PYTHON%20CHANDRA/Accuknox/.dockerignore), [.gitattributes](file:///c:/PYTHON%20CHANDRA/Accuknox/.gitattributes) | PASS | `ubuntu:24.04` image installs `bash`, `fortune-mod`, `fortunes-min`, `cowsay`, `netcat-openbsd`; sets `PATH=/usr/games:...`; runs as explicit non-root UID/GID `10001` (`wisecow`) exposing port `4499`. | — |
| **PS1-03** | Build and verify a working Docker container image of the Wisecow application. | Dockerization | `PASS` | [Dockerfile](file:///c:/PYTHON%20CHANDRA/Accuknox/Dockerfile) | PASS | Built on Docker Engine `29.5.3` (audited on `wisecow:audit`); ran container (`uid=10001`); `curl` returned `HTTP/1.1 200` with `<pre>` cowsay output; `app_health_checker.py` verified 3/3 checks `'up'` (`100.00%` uptime). | — |
| **PS1-04** | Craft Kubernetes manifest files for deploying the Wisecow application in a Kubernetes environment. | Kubernetes Deployment | `PASS` | [k8s/deployment.yaml](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/deployment.yaml) | PASS | Deployed on **Docker Desktop Kubernetes (`v1.34.1`)** (`2/2` READY/AVAILABLE, `runAsUser: 10001`). Note: `dx5xj` had 2 historical liveness-timeout restarts (>26m prior), both Pods `1/1 Running`. (Also previously validated on temporary `k3s`.) | — |
| **PS1-05** | Expose the Wisecow app as a Kubernetes Service for accessibility. | Kubernetes Deployment | `PASS` | [k8s/service.yaml](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/service.yaml) | PASS | Deployed `wisecow-service` (`NodePort`, `80:30499/TCP`, endpoints `10.1.0.6:4499,10.1.0.7:4499`) on `docker-desktop`. `curl http://127.0.0.1:30499` returned `HTTP/1.1 200` cowsay response; `app_health_checker.py` verified `2/2` `'up'`. | — |
| **PS1-06** | Implement a GitHub Actions workflow automating the build and push of the Docker image to a container registry whenever changes are committed to the repository. | CI/CD (Mandatory) | `PASS` | [.github/workflows/ci-cd.yml](file:///c:/PYTHON%20CHANDRA/Accuknox/.github/workflows/ci-cd.yml) | PASS | Latest verified CI run [`49762489315`](https://github.com/chandrabhanu18/Accuknox-DevOps-assessment/actions/runs/49762489315) on commit `a44821f`: `Test Problem Statement 2 Python Scripts` (`success`) and `Build and Push Wisecow Docker Image` (`success`, pushed to `ghcr.io/chandrabhanu18/wisecow`). | — |
| **PS1-07** | Host all required artifacts in a public GitHub repository (per confirmed `CONF-01`). | Repository / Artifacts | `PASS` | `https://github.com/chandrabhanu18/Accuknox-DevOps-assessment` | PASS | Pushed `main` branch (`a44821f`) to `https://github.com/chandrabhanu18/Accuknox-DevOps-assessment`; GitHub API confirmed `private: false` (Public), `default_branch: main`. | — |

### Challenge Goals (Problem Statement 1)

| Req ID | Exact Assessment Requirement | Category | Implementation Status | Related Source Files | Testing Status | Evidence / Verification Details | Pending Actions |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **PS1-CG-01** | **Continuous Deployment [Challenge Goal]:** Automatically deploy the updated application to the Kubernetes environment following successful image builds. | CI/CD (Challenge Goal) | `PARTIAL` (`NOT COMPLETED`) | [.github/workflows/ci-cd.yml](file:///c:/PYTHON%20CHANDRA/Accuknox/.github/workflows/ci-cd.yml) | Skipped in CI | Workflow `deploy-to-kubernetes` job is implemented, but in latest run [`49762489315`](https://github.com/chandrabhanu18/Accuknox-DevOps-assessment/actions/runs/49762489315) (`a44821f`) the job finished `completed / skipped` because `ENABLE_K8S_CD != 'true'` and no remote cluster `KUBECONFIG_B64` is configured. Cloud GKE deployment & Cloud CD are **NOT COMPLETED** per local-only constraint. | Configure reachable cloud K8s cluster (`KUBECONFIG_B64` + `ENABLE_K8S_CD=true`) if automated CD execution is desired. |
| **PS1-CG-02** | **TLS Implementation [Challenge Goal]:** Ensure that the Wisecow application supports secure TLS communication. | Security / TLS (Challenge Goal) | `PARTIAL` (Local Self-Signed `PASS`) | [k8s/ingress.yaml](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/ingress.yaml), [k8s/traefik-values.yaml](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/traefik-values.yaml), [k8s/generate-tls-cert.sh](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/generate-tls-cert.sh) | Local HTTPS Passed | Verified locally on **Docker Desktop Kubernetes (`v1.34.1`)** with Traefik `v3.8.2` (`traefik/traefik` chart `v43.3.0`), `wisecow-tls` (`kubernetes.io/tls`), and `wisecow-ingress`: HTTP→HTTPS redirect (`308`/`301`), `HTTP/1.1 200 OK` over HTTPS `:443`, and `openssl s_client` SAN (`DNS:wisecow.local, DNS:localhost, IP:127.0.0.1`). Uses a **self-signed** certificate for local testing only—not production CA-trusted TLS. | Production requires a publicly trusted CA certificate (e.g., `cert-manager` + Let's Encrypt). |

### Docker Desktop Kubernetes & Local HTTPS Verification Breakdown

| Component | Status | Evidence / Verification Details | Pending Actions |
| :--- | :--- | :--- | :--- |
| **Local Kubernetes cluster** (`docker-desktop`) | `PASS` | `kubectl config current-context` = `docker-desktop`; node `docker-desktop` `Ready` (`v1.34.1`, `docker://29.5.3`). | — |
| **Docker image** (`ghcr.io/chandrabhanu18/wisecow:latest`) | `PASS` | Pulled & running in `wisecow-deployment` (`sha256:a0c5c88f...`). | — |
| **Deployment** (`wisecow-deployment`) | `PASS` | `2/2` READY, UP-TO-DATE, AVAILABLE. | — |
| **Two application replicas** | `PASS` | Both `wisecow-deployment-86b67c88cd-dx5xj` and `vh6sz` are `1/1 Running` and healthy. | — |
| **Kubernetes Service** (`wisecow-service`) | `PASS` | `NodePort` `10.108.224.6` (`80:30499/TCP`) with endpoints `10.1.0.6:4499,10.1.0.7:4499`; verified via `port-forward`, API service proxy, `curl`, and `app_health_checker.py` (`2/2` `'up'`). | — |
| **Application accessibility** | `PASS` | Responds with HTTP `200` and `<pre>` cowsay ASCII output via Service and HTTPS Ingress. | — |
| **NGINX Ingress Controller (Rejected)** | `SKIPPED` | User rejected `ingress-nginx` because the project was retired in March 2026. | Replaced with official Traefik Helm chart (`v43.3.0`). |
| **Traefik Ingress Controller** (`traefik` namespace) | `PASS` | Helm `v4.3.3` installed `traefik/traefik` `v43.3.0` (`Traefik v3.8.2`) using [k8s/traefik-values.yaml](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/traefik-values.yaml). `pod/traefik-67f5b549b8-hjqmp` `1/1 Running` (`0` restarts); `service/traefik` `LoadBalancer` (`EXTERNAL-IP: localhost`, `80:32530/TCP,443:32008/TCP`); `IngressClass` `traefik` created. | — |
| **Ingress routing** (`wisecow-ingress`) | `PASS` | Applied [k8s/ingress.yaml](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/ingress.yaml) (`ingressClassName: traefik`); `kubectl describe ingress wisecow-ingress` confirms `wisecow.local / -> wisecow-service:80 (10.1.0.6:4499,10.1.0.7:4499)`. | — |
| **HTTPS (Local Self-Signed)** (`https://wisecow.local`) | `PASS` *(Local Self-Signed Only)* | `secret/wisecow-tls` (`kubernetes.io/tls`) applied; `http://wisecow.local` redirects (`308`/`301`) to `https://wisecow.local/`; `curl -k --resolve wisecow.local:443:127.0.0.1 https://wisecow.local` returns `HTTP/1.1 200 OK` Wisecow output; `openssl s_client` confirms `CN=wisecow.local` & SAN `DNS:wisecow.local, DNS:localhost, IP:127.0.0.1`. Not production CA-trusted. | Optional: add `127.0.0.1 wisecow.local` to Windows `hosts` file for direct browser access. |
| **Cloud GKE deployment** | `NOT COMPLETED` | Intentionally skipped per user constraint (no GCP billing / cloud resources). | — |
| **Cloud Continuous Deployment** | `NOT COMPLETED` | Intentionally skipped per user constraint (no GCP billing / cloud resources). | — |

---

## Problem Statement 2: Automation Scripts (Bash or Python — Select Any Two)

*Selected Objectives: **Objective 2 (Automated Backup Solution)** and **Objective 3 (Log File Analyzer)**.*  
*Additional Implemented Scripts: **Objective 1 (System Health Monitoring Script)** and **Objective 4 (Application Health Checker)**.*

### Selected Objective 2: Automated Backup Solution

| Req ID | Exact Assessment Requirement | Category | Implementation Status | Related Source Files | Testing Status | Evidence / Verification Details | Pending Actions |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **PS2-2-01** | **Objective 2 — Automated Backup Solution:** Automate backup of a specified directory to a remote server or cloud storage and report success or failure. | Selected PS2 Objective 2 | `PASS` | [scripts/automated_backup.py](file:///c:/PYTHON%20CHANDRA/Accuknox/scripts/automated_backup.py), [tests/test_automated_backup.py](file:///c:/PYTHON%20CHANDRA/Accuknox/tests/test_automated_backup.py) | PASS | Real SSH/SCP (`127.0.0.1:2222`, exit `0`) and `rsync` (exit `0`) transfers succeeded against a local Ubuntu WSL2 SSH test server (not an external production server or AWS S3 bucket). Verified remote archive existence, remote `SHA-256` match (`88a8e990...`), and extracted file parity (`diff -rq` exit `0`, matching source SHA-256s). Failure tests (invalid destination, unavailable SSH port `22299`, nonexistent remote path) all exited `1` with `Backup FAILURE`. Temporary `sshd` stopped, `/tmp/accuknox_*` cleaned up, and git tree remained clean. (`4/4` unit tests also pass.) | — |

### Selected Objective 3: Log File Analyzer

| Req ID | Exact Assessment Requirement | Category | Implementation Status | Related Source Files | Testing Status | Evidence / Verification Details | Pending Actions |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **PS2-3-01** | **Objective 3 — Log File Analyzer:** Analyze web server logs (Apache/Nginx) for 404 errors, most requested pages, and top IPs, outputting a summarized report. | Selected PS2 Objective 3 | `PASS` | [scripts/log_file_analyzer.py](file:///c:/PYTHON%20CHANDRA/Accuknox/scripts/log_file_analyzer.py), [tests/test_log_file_analyzer.py](file:///c:/PYTHON%20CHANDRA/Accuknox/tests/test_log_file_analyzer.py) | PASS | Parses Apache/Nginx logs for 404 counts, top pages, top client IPs, status breakdowns, and bytes transferred with malformed-line resilience. `4/4` unit tests + independent WSL2 sample log verification (`2` 404 errors, top pages `/home` & `/secret`, top IPs, `1` malformed line skipped) passed. | — |

### Additional Implemented Script — Objective 1: System Health Monitoring Script

| Req ID | Exact Assessment Requirement | Category | Implementation Status | Related Source Files | Testing Status | Evidence / Verification Details | Pending Actions |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **PS2-1-01** | Develop a script (Python or Bash) that monitors the health of a Linux system. | Additional PS2 Script (Obj 1) | `PASS` | [scripts/system_health_monitor.py](file:///c:/PYTHON%20CHANDRA/Accuknox/scripts/system_health_monitor.py) | PASS | Pure Python 3 stdlib script reading Linux `/proc` and filesystem stats. Executed natively inside Ubuntu WSL2 (`Linux 6.18.58.1-microsoft-standard-WSL2`). | — |
| **PS2-1-02** | Check CPU usage and alert if exceeding predefined threshold (e.g., CPU usage > 80%). | Additional PS2 Script (Obj 1) | `PASS` | [scripts/system_health_monitor.py](file:///c:/PYTHON%20CHANDRA/Accuknox/scripts/system_health_monitor.py) | PASS | Reads `/proc/stat` across sampling interval; alerts on `> 80.0%` default (configurable). Verified by unit test (`90% > 80%`) and live WSL2 run (`3.76% > 0%`). | — |
| **PS2-1-03** | Check memory usage and alert if exceeding predefined threshold. | Additional PS2 Script (Obj 1) | `PASS` | [scripts/system_health_monitor.py](file:///c:/PYTHON%20CHANDRA/Accuknox/scripts/system_health_monitor.py) | PASS | Parses `/proc/meminfo` (`MemTotal`, `MemAvailable`); alerts on `> 80.0%` default. Verified by unit test (`90% > 80%`) and live WSL2 run (`27.79% > 0%`). | — |
| **PS2-1-04** | Check disk space usage and alert if exceeding predefined threshold. | Additional PS2 Script (Obj 1) | `PASS` | [scripts/system_health_monitor.py](file:///c:/PYTHON%20CHANDRA/Accuknox/scripts/system_health_monitor.py) | PASS | Checks `shutil.disk_usage`; alerts on `> 80.0%` default. Verified by unit test (`92% > 85%`) and live WSL2 run (`0.41% > 0%`). | — |
| **PS2-1-05** | Check running processes (count / status / threshold) and alert if exceeding predefined threshold. | Additional PS2 Script (Obj 1) | `PASS` | [scripts/system_health_monitor.py](file:///c:/PYTHON%20CHANDRA/Accuknox/scripts/system_health_monitor.py) | PASS | Counts PIDs and `'R'` state processes in `/proc`; alerts on `> 300` default. Verified by unit test (`4 > 2`) and live WSL2 run (`6 > 0`). | — |
| **PS2-1-06** | Send alerts to the console and/or a log file when any metric exceeds predefined thresholds. | Additional PS2 Script (Obj 1) | `PASS` | [scripts/system_health_monitor.py](file:///c:/PYTHON%20CHANDRA/Accuknox/scripts/system_health_monitor.py) | PASS | Logs timestamped `WARNING` alerts (`ALERT: ...`) to stdout and `--log-file`; returns exit code `1` on alert, `0` when healthy, `2` on error. | — |
| **PS2-1-07** | Verify script runs successfully in Linux (Docker/WSL) and passes functional & error-handling tests. | Testing & Verification | `PASS` | [tests/test_system_health_monitor.py](file:///c:/PYTHON%20CHANDRA/Accuknox/tests/test_system_health_monitor.py) | PASS | 6/6 unit tests passed (healthy, all-thresholds alert, JSON mode, missing `/proc`, malformed `/proc/stat`/`meminfo`, invalid disk path); live WSL2 execution passed (`exit 0`). | — |

### Additional Implemented Script — Objective 4: Application Health Checker

| Req ID | Exact Assessment Requirement | Category | Implementation Status | Related Source Files | Testing Status | Evidence / Verification Details | Pending Actions |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **PS2-4-01** | Write a script (Python or Bash) that can check the uptime of an application and determine if it is functioning correctly or not. | Additional PS2 Script (Obj 4) | `PASS` | [scripts/app_health_checker.py](file:///c:/PYTHON%20CHANDRA/Accuknox/scripts/app_health_checker.py) | PASS | Supports single/multi-check uptime calculation (`up_checks / total_checks * 100`), latency, console/file logging, and JSON output. | — |
| **PS2-4-02** | Accurately assess the application's status by checking HTTP status codes. | Additional PS2 Script (Obj 4) | `PASS` | [scripts/app_health_checker.py](file:///c:/PYTHON%20CHANDRA/Accuknox/scripts/app_health_checker.py) | PASS | Evaluates HTTP status codes (`200-299` default, configurable via `--expected-status`); tested `200`, `404`, `500`, `503`, and Wisecow raw `HTTP/1.1 200`. | — |
| **PS2-4-03** | Detect and report if the application is `'up'` (functioning correctly) or `'down'` (unavailable or not responding). | Additional PS2 Script (Obj 4) | `PASS` | [scripts/app_health_checker.py](file:///c:/PYTHON%20CHANDRA/Accuknox/scripts/app_health_checker.py) | PASS | Explicitly outputs `'up'` or `'down'` with exit codes (`0` all up, `1` down, `2` invalid input). Verified against Docker container (`3/3` `'up'`) and Docker Desktop `wisecow-service` `NodePort 30499` (`2/2` `'up'`). | — |
| **PS2-4-04** | Test against live endpoints (including Wisecow), HTTP error status codes, unreachable ports, invalid URLs, and timeouts. | Testing & Verification | `PASS` | [tests/test_app_health_checker.py](file:///c:/PYTHON%20CHANDRA/Accuknox/tests/test_app_health_checker.py) | PASS | 7/7 tests in `test_app_health_checker.py` passed (`21/21` total suite passed in Ubuntu WSL2) + live `wisecow-service` `NodePort` probe passed. | — |

---

## Expected Artifacts & Supporting Deliverables Audit

| Artifact ID | Required Artifact (PDF + Supporting Deliverables) | Source in Prompt/PDF | Present Locally | Present in GitHub Repo | Verified | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **ART-01** | Wisecow original application source code (`nyrahul/wisecow`) | PDF Expected Artifacts | Yes | Yes | Yes | [wisecow.sh](file:///c:/PYTHON%20CHANDRA/Accuknox/wisecow.sh), [LICENSE](file:///c:/PYTHON%20CHANDRA/Accuknox/LICENSE) at repo root. |
| **ART-02** | `Dockerfile` for Wisecow application | PDF Expected Artifacts | Yes | Yes | Yes | Built & runtime-verified (`wisecow:local`). |
| **ART-03** | Kubernetes Deployment manifest(s) | PDF Expected Artifacts | Yes | Yes | Yes | [k8s/deployment.yaml](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/deployment.yaml) verified on `k3s`. |
| **ART-04** | Kubernetes Service manifest(s) (and Traefik Ingress/TLS manifests for Challenge Goal) | PDF K8s Req & Expected Artifacts | Yes | Yes | Yes | [k8s/service.yaml](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/service.yaml), [k8s/ingress.yaml](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/ingress.yaml), [k8s/traefik-values.yaml](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/traefik-values.yaml), [k8s/generate-tls-cert.sh](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/generate-tls-cert.sh) verified on `docker-desktop`. |
| **ART-05** | CI/CD pipeline configuration & GitHub Actions workflow file | PDF Expected Artifacts | Yes | Yes | Yes | [.github/workflows/ci-cd.yml](file:///c:/PYTHON%20CHANDRA/Accuknox/.github/workflows/ci-cd.yml); latest CI run `49762489315` (`a44821f`) passed. |
| **ART-06** | System Health Monitoring Python script (Additional Obj 1) | PDF PS2 Objective 1 | Yes | Yes | Yes | [scripts/system_health_monitor.py](file:///c:/PYTHON%20CHANDRA/Accuknox/scripts/system_health_monitor.py) + tests passed. |
| **ART-07** | Application Health Checker Python script (Additional Obj 4) | PDF PS2 Objective 4 | Yes | Yes | Yes | [scripts/app_health_checker.py](file:///c:/PYTHON%20CHANDRA/Accuknox/scripts/app_health_checker.py) + tests passed. |
| **ART-07B** | Automated Backup Solution Python script (Selected Obj 2) | PDF PS2 Objective 2 | Yes | Yes | Yes | [scripts/automated_backup.py](file:///c:/PYTHON%20CHANDRA/Accuknox/scripts/automated_backup.py) + tests & WSL2 SSH/rsync passed. |
| **ART-07C** | Log File Analyzer Python script (Selected Obj 3) | PDF PS2 Objective 3 | Yes | Yes | Yes | [scripts/log_file_analyzer.py](file:///c:/PYTHON%20CHANDRA/Accuknox/scripts/log_file_analyzer.py) + tests passed. |
| **ART-08** | `README.md` supporting documentation | Prompt Supporting Deliverable | Yes | Yes | Yes | [README.md](file:///c:/PYTHON%20CHANDRA/Accuknox/README.md). |
| **ART-09** | `ASSESSMENT_TRACKER.md` | Prompt Section 2 | Yes | Yes | Yes | Continuously updated. |
| **ART-10** | `FINAL_ASSESSMENT_REPORT.md` | Prompt Section 9 | Yes | Yes | Yes | [FINAL_ASSESSMENT_REPORT.md](file:///c:/PYTHON%20CHANDRA/Accuknox/FINAL_ASSESSMENT_REPORT.md). |

---

## Milestone Audit Log

- **Milestone 1 (PDF Audit & Tracker Initialization):** Extracted all requirements, challenge goals, expected artifacts, selected PS2 objectives, and `CONF-01` visibility conflict.
- **Milestone 2 (Environment & Wisecow Source):** Cloned `nyrahul/wisecow`, verified Docker Engine `29.5.3` and Ubuntu WSL2 (`Python 3.14.4`).
- **Milestone 3 (Docker, Scripts & Tests):** Built and verified `wisecow:local` Docker image (fixing missing `fortunes-min`); implemented and verified both PS2 Python scripts (`13/13` tests + live WSL2 + live Docker container).
- **Milestone 4 (Live Kubernetes & TLS Verification):** Confirmed `CONF-01` (`Public` repo) and launched temporary `rancher/k3s:v1.31.4-k3s1` cluster; caught and fixed UID mismatch (`1000` vs `1001` -> unified `10001`); verified `wisecow-deployment` (`2/2 Running`), `wisecow-service` (`NodePort 30499`), and `wisecow-ingress` HTTPS TLS (`https://wisecow.local:8443` + `openssl s_client`), then cleaned up temporary `k3s` container.
- **Milestone 5 (Final Compliance Reporting & Local Git Commit):** Completed `FINAL_ASSESSMENT_REPORT.md`, re-verified `13/13` Python tests, and prepared clean local `main` git branch ready for push to a public GitHub repository.
- **Milestone 6 (GitHub Push & Remote CI Verification):** Pushed `main` to `https://github.com/chandrabhanu18/Accuknox-DevOps-assessment` (Public); historical CI run `49261971894` (`76a155b`) passed `Test Problem Statement 2 Python Scripts` & `Build and Push Wisecow Docker Image` (later superseded by run `49762489315` on `a44821f`).
- **Milestone 8 (Traefik Research & Revised Plan — Milestone 2):** Rejected retired `ingress-nginx`; researched official Traefik Proxy `v3.8.2` / Helm chart `v43.3.0` (`kubeVersion >= 1.30.0-0`, MIT/Apache-2.0). Confirmed `helm` CLI is not yet installed locally; awaiting user approval for Helm + Traefik installation plan.
- **Milestone 9 (Traefik Installation & Verification — Milestone 3):** Verified ports `80` and `443` were free, installed `Helm v4.3.3` via `winget`, added official `https://traefik.github.io/charts` repo, and installed `traefik/traefik` `v43.3.0` (`docker.io/traefik:v3.8.2`) into namespace `traefik` with [k8s/traefik-values.yaml](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/traefik-values.yaml). Verified `traefik` Pod `1/1 Running`, `LoadBalancer` Service (`EXTERNAL-IP: localhost` on `80`/`443`), `IngressClass` `traefik`, Kubernetes API provider logs, and live HTTP→HTTPS `308` redirect on `127.0.0.1:80`. Existing `wisecow-deployment` and `wisecow-service` remained undisturbed.
- **Milestone 10 (Traefik Ingress & Local HTTPS Verification — Milestones 4–6):** Added `*.key`, `*.crt`, `*.pem` exclusions to `.gitignore`; updated [k8s/ingress.yaml](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/ingress.yaml) for Traefik (`ingressClassName: traefik`, removed NGINX annotations); generated self-signed `wisecow-tls` Secret via [k8s/generate-tls-cert.sh](file:///c:/PYTHON%20CHANDRA/Accuknox/k8s/generate-tls-cert.sh); applied Ingress and verified `http://wisecow.local` redirect (`308`/`301`), `https://wisecow.local` `HTTP/1.1 200 OK` Wisecow response, and TLS cert subject/SAN via `openssl s_client`. Cloud GKE deployment & Cloud Continuous Deployment remain `NOT COMPLETED`.
- **Milestone 11 (End-to-End Remote SSH Backup Verification):** Installed `openssh-server` in Ubuntu WSL2 and ran an isolated `sshd` test server on `127.0.0.1:2222` (without modifying `/etc/ssh/sshd_config`). Executed `scripts/automated_backup.py` in `--target-type ssh` (`scp`) and `--target-type rsync` modes (both exit `0`), verified remote archive existence, remote `SHA-256` checksum match, and extracted file comparison (`diff -rq` exit `0`), verified failure handling (invalid destination, port `22299` timeout, nonexistent remote path — all exit `1` with `Backup FAILURE`), stopped the temporary `sshd` daemon, removed `/tmp/accuknox_*` files, and confirmed a clean git working tree. Marked `PS2-2-01` `PASS` (local Ubuntu WSL2 SSH server; external production SSH and live AWS S3 were not tested).
