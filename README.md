# CloudNotes — Full-Stack Notes Application & End-to-End DevOps Platform

> **Capstone Project — DevOps & Cloud Engineering**  
> **Student Name:** Kashish , Mehak Arora , Pratik Yadav
> **Roll No:** 2301730294 , 2301730307, 2301730303 
> **Degree & Branch:** B.Tech – Computer Science and Engineering (AI/ML)  
> **Section:** Section E  

---

## 📌 Executive Summary

**CloudNotes** is a production-ready, full-stack Notes management web application built with **Flask**, **PostgreSQL / SQLite**, and a responsive mobile-first UI, engineered alongside a complete **11-Phase DevOps Lifecycle** spanning Git workflows, Jenkins CI, Docker, Kubernetes, Ansible, Terraform, Prometheus + Grafana monitoring, Fluentd centralized logging, security hardening, Blue-Green deployment, and ArgoCD GitOps.

---

## ✅ Functional Requirements Coverage

| Requirement | Implementation Details |
| :--- | :--- |
| **User Login** | Registration & login via HTML views (`/login`, `/register`) and REST APIs (`/api/auth/register`, `/api/auth/login`, `/api/auth/logout`, `/api/auth/me`) using PBKDF2 password hashing (`werkzeug.security`) + session cookies & signed Bearer tokens (`itsdangerous`). |
| **CRUD Operations** | Create, Read (list, search, category filter, single item), Update (`PUT`/`PATCH`), Pin/Unpin, and Delete notes per authenticated user. |
| **Database Connectivity** | Unified parameterized database layer (`app/db.py`) supporting **PostgreSQL** (`DATABASE_URL=postgresql://...` in Docker/Kubernetes) and **SQLite** (local/CI testing). |
| **Responsive Web Interface** | Mobile-first dark-mode UI (`app/templates/`, `app/static/css/style.css`, `app/static/js/app.js`) with CSS Grid/Flexbox adapting seamlessly across mobile, tablet, and desktop. |
| **REST APIs** | JSON endpoints under `/api/auth/*` and `/api/notes/*`, plus `/health`, `/ready`, and `/metrics`. |
| **Error Handling** | Centralized JSON & HTML error handlers (`400`, `401`, `404`, `405`, `500`), strict input validation, and user-isolation checks. |

---

## ⚙️ DevOps Architecture (Phases 1–11)

### Phase 1: Version Control (Git & GitHub)
Demonstrate branch creation, merging, merge-conflict resolution, and clean commit history:
```bash
git init
git add .
git commit -m "feat: initial CloudNotes app and DevOps pipeline"
git branch -M main
git remote add origin https://github.com/<your-username>/devops-notes-application.git
git push -u origin main

# Feature branching & merge conflict resolution workflow
git checkout -b feature/notes-search
# ... edit files, commit ...
git checkout main
git merge feature/notes-search
# If conflict occurs: edit conflicted markers (<<<<<<<, =======, >>>>>>>), then:
git add <conflicted-file>
git commit -m "chore: resolve merge conflict in notes search"
```

### Phase 2: Continuous Integration (Jenkins)
* File: `Jenkinsfile`
* Configured with `triggers { githubPush() }` to execute automatically after every `git push`.
* Stages: **Checkout SCM → Automatic Build (`py_compile`) → Automatic Testing (`flake8` + `pytest` JUnit report) → SonarQube Code Analysis → Automatic Packaging (`docker build`, `.tar` artifact archive, Trivy image scan) → Secure Registry Push (`withCredentials`) → GitOps Manifest Update**.

### Phase 3: Docker
* Files: `Dockerfile`, `.dockerignore`, `docker-compose.yml`
* Multi-stage build (`python:3.12-slim`) running as non-root user `appuser` (`UID 10001`) with Gunicorn and `HEALTHCHECK`.
* Run full stack locally:
```bash
docker compose up --build -d
```
Services started: `notes-app` (`:5000`), `postgres` (`:5432`), `prometheus` (`:9090`), `grafana` (`:3000`), `fluentd` (`:24224`).

### Phase 4: Kubernetes
* Directory: `k8s/` (`namespace.yaml`, `configmap.yaml`, `secret.yaml`, `pvc.yaml`, `postgres-deployment.yaml`, `deployment.yaml`, `service.yaml`, `rbac.yaml`)
* Deploy & demonstrate **Scaling, Rolling Update, and Rollback**:
```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/

# 1. Scaling
kubectl scale deployment/cloudnotes-app -n cloudnotes --replicas=5

# 2. Rolling Update
kubectl set image deployment/cloudnotes-app cloudnotes-app=kashish2301730294/cloudnotes-app:1.1.0 -n cloudnotes
kubectl rollout status deployment/cloudnotes-app -n cloudnotes

# 3. Rollback
kubectl rollout history deployment/cloudnotes-app -n cloudnotes
kubectl rollout undo deployment/cloudnotes-app -n cloudnotes
```

### Phase 5: Ansible
* Directory: `ansible/`
  * `playbook-docker.yml` — Docker Engine & Compose installation + daemon log configuration
  * `playbook-k8s.yml` — Kubernetes (`kubelet`, `kubeadm`, `kubectl`), swapoff, sysctl, containerd setup
  * `playbook-deploy.yml` — Automated deployment of K8s manifests & rollout verification
  * `playbook-config.yml` — Host configuration management, logrotate, and UFW firewall rules
```bash
ansible-playbook -i ansible/inventory.ini ansible/playbook-docker.yml
ansible-playbook -i ansible/inventory.ini ansible/playbook-k8s.yml
ansible-playbook -i ansible/inventory.ini ansible/playbook-config.yml
ansible-playbook -i ansible/inventory.ini ansible/playbook-deploy.yml
```

### Phase 6: Terraform
* Directory: `terraform/` (`main.tf`, `variables.tf`, `outputs.tf`, `terraform.tfvars.example`, `modules/network/`, `modules/compute_k8s/`)
```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform plan
terraform apply
```

### Phase 7: Monitoring (Prometheus & Grafana)
* Files: `monitoring/prometheus.yml`, `monitoring/alert_rules.yml`, `monitoring/grafana/provisioning/`, `monitoring/grafana/dashboards/notes-app-dashboard.json`
* App exposes Prometheus metrics at `/metrics` (`http_requests_total`, `http_request_duration_seconds_*`, `notes_created_total`, `notes_updated_total`, `notes_deleted_total`, `auth_logins_total`).
* Grafana dashboard monitors **CPU**, **Memory**, **Container Health (`up`)**, and **Application Metrics**.

### Phase 8: Centralized Logging (Fluentd)
* Files: `logging/fluentd/fluent.conf`, `logging/fluentd/fluentd-daemonset.yaml`
* App emits structured JSON logs (`JsonLogFormatter` in `app/__init__.py`).
* Fluentd collects **Application Logs** (Docker `fluentd` log driver on port `24224`), **Container Logs** (`/var/log/containers/*.log`), and **Kubernetes Pod Logs** (`/var/log/pods/...`).

### Phase 9: Security
* **SonarQube Code Analysis:** `sonar-project.properties` integrated into `Jenkinsfile`
* **Secret Management:** `.env.example`, Kubernetes `Secret` (`k8s/secret.yaml`), no hardcoded production secrets
* **Secure Docker Images:** Multi-stage slim image, non-root `appuser`, dropped Linux capabilities (`capabilities.drop: ["ALL"]`) in `k8s/deployment.yaml`, Trivy vulnerability scan in `Jenkinsfile`
* **Role-Based Access Control (RBAC):** `k8s/rbac.yaml` (`ServiceAccount`, `Role`, `RoleBinding` with `automountServiceAccountToken: false`)
* **Secure Credentials in Jenkins:** `withCredentials` bindings for `sonarqube-token`, `dockerhub-credentials`, and `github-pat`

### Phase 10: Deployment Strategy (Blue-Green Deployment)
* Directory: `k8s/deployment-strategy/blue-green/` (`blue-deployment.yaml`, `green-deployment.yaml`, `service-switch.yaml`, `switch-traffic.sh`)
```bash
kubectl apply -f k8s/deployment-strategy/blue-green/
./k8s/deployment-strategy/blue-green/switch-traffic.sh green
```

### Phase 11: GitOps (ArgoCD)
* Directory: `gitops/argocd/` (`project.yaml`, `application.yaml`, `kustomization.yaml`)
* Configured with automated sync (`prune: true`, `selfHeal: true`) tracking `k8s/` on `main`:
```bash
kubectl apply -f gitops/argocd/project.yaml
kubectl apply -f gitops/argocd/application.yaml
```

---

## 🚀 Local Setup & Testing

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
python run.py
```
Then open `http://localhost:5000` in your browser.

---

## 👨‍🎓 Author Information
* **Name:** Kashish
* **Roll Number:** 2301730294
* **Degree:** B.Tech – Computer Science and Engineering (AI/ML)
* **Section:** Section E
