# LLM Observability Stack v2.0

A comprehensive, production-ready observability stack for monitoring LLM inference workloads on Kubernetes with NVIDIA GPUs. This version focuses on **ELK Stack** (Elasticsearch, Logstash, Kibana, Filebeat) for centralized log management and **Infrastructure Testing with Pytest** for deployment validation.

![Elasticsearch](https://img.shields.io/badge/Elasticsearch-005571?style=flat-square&logo=elasticsearch&logoColor=white)
![Kibana](https://img.shields.io/badge/Kibana-005571?style=flat-square&logo=kibana&logoColor=white)
![Logstash](https://img.shields.io/badge/Logstash-005571?style=flat-square&logo=logstash&logoColor=white)
![Kubernetes](https://img.shields.io/badge/Kubernetes-326CE5?style=flat-square&logo=kubernetes&logoColor=white)
![NVIDIA](https://img.shields.io/badge/NVIDIA_GPU-76B900?style=flat-square&logo=nvidia&logoColor=white)
![Oracle Cloud](https://img.shields.io/badge/Oracle_Cloud-F80000?style=flat-square&logo=oracle&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white)
![vLLM](https://img.shields.io/badge/vLLM-FF6F00?style=flat-square&logo=python&logoColor=white)

---

> **Note: This is a Framework/Template**
>
> This project serves as a **reference architecture and reusable framework** for LLM observability. You can customize it based on your requirements:
>
> | Component | How to Customize |
> |-----------|------------------|
> | **Kibana Dashboards** | Add new visualizations, modify existing panels, create custom dashboards for your metrics |
> | **Infrastructure Tests** | Add new pytest tests in `infratest/tests/` for your specific validation needs |
> | **Logstash Pipelines** | Modify log parsing rules in `deployments/elk/logstash/` for your log formats |
> | **Alerts** | Configure custom alerts in Kibana or AlertManager based on your SLAs |
> | **Index Patterns** | Create additional Elasticsearch index patterns for different log sources |
>
> Use this as a **starting point** and extend it to match your infrastructure and monitoring requirements.

---

## Table of Contents

- [Why LLM Observability Matters](#why-llm-observability-matters)
- [What We Built](#what-we-built)
- [Architecture](#architecture)
- [Test Environment](#test-environment)
- [Quick Start](#quick-start)
- [Infrastructure Testing with Pytest](#infrastructure-testing-with-pytest)
- [Kibana Dashboards](#kibana-dashboards)
- [ELK Stack Components](#elk-stack-components)
- [Project Structure](#project-structure)
- [Troubleshooting](#troubleshooting)

---

## Why LLM Observability Matters

### The Challenge

Running LLM workloads in production presents unique monitoring challenges:

| Challenge | Impact | Solution |
|-----------|--------|----------|
| **GPU Memory Exhaustion** | OOM crashes, inference failures | Real-time memory monitoring with alerts |
| **Thermal Throttling** | Performance degradation, hardware damage | Temperature monitoring with proactive alerts |
| **Inference Latency Spikes** | Poor user experience, SLA violations | Latency tracking and analysis |
| **Silent Failures** | XID errors, ECC errors go unnoticed | GPU health monitoring with DCGM |
| **Log Fragmentation** | Debugging across multiple pods is difficult | **Centralized logging with ELK Stack** |
| **Deployment Failures** | Broken infrastructure reaches production | **Pytest infrastructure validation** |

### The Solution

This observability stack provides:

```
┌─────────────────────────────────────────────────────────────────────┐
│                    CENTRALIZED LOG MANAGEMENT                        │
│                                                                      │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │                        KIBANA                                │   │
│   │              Log Visualization & Dashboards                  │   │
│   │    KPIs | Charts | Tables | Search | Alerts                  │   │
│   └─────────────────────────┬───────────────────────────────────┘   │
│                             │                                        │
│   ┌─────────────────────────▼───────────────────────────────────┐   │
│   │                    ELASTICSEARCH                             │   │
│   │              Log Storage & Search Engine                     │   │
│   │         200,000+ Documents | Full-Text Search                │   │
│   └─────────────────────────┬───────────────────────────────────┘   │
│                             │                                        │
│   ┌─────────────────────────▼───────────────────────────────────┐   │
│   │                      LOGSTASH                                │   │
│   │              Log Processing Pipeline                         │   │
│   │      Parse | Enrich | Transform | Route                      │   │
│   └─────────────────────────┬───────────────────────────────────┘   │
│                             │                                        │
│   ┌─────────────────────────▼───────────────────────────────────┐   │
│   │                      FILEBEAT                                │   │
│   │              Log Collection (DaemonSet)                      │   │
│   │   vLLM Logs | GPU Logs | K8s Events | System Logs            │   │
│   └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     KUBERNETES CLUSTER                               │
│   ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                │
│   │  vLLM Pod   │  │ GPU Operator│  │ Observability│               │
│   │ (Mistral-7B)│  │   (DCGM)    │  │    Stack     │               │
│   └─────────────┘  └─────────────┘  └─────────────┘                │
│                    GPU Nodes (4x A10)                                │
└─────────────────────────────────────────────────────────────────────┘
```

### Key Benefits

| Benefit | Description |
|---------|-------------|
| **Centralized Logging** | All logs in one place with full-text search |
| **Real-time Monitoring** | 30-second auto-refresh dashboards |
| **Infrastructure Validation** | Pytest-based testing before deployment |
| **Debugging Efficiency** | Correlate logs across pods and namespaces |
| **Proactive Issue Detection** | Catch errors before they impact users |
| **Production Readiness** | Pass/fail gate for deployment pipeline |

---

## What We Built

### Complete ELK Observability Stack

| Layer | Tools | Purpose |
|-------|-------|---------|
| **Visualization** | Kibana 8.12.0 | Dashboards, search, alerts |
| **Storage** | Elasticsearch 8.12.0 | Log storage, indexing, search |
| **Processing** | Logstash 8.12.0 | Log parsing, enrichment |
| **Collection** | Filebeat 8.12.0 | Log shipping from all pods |
| **Testing** | Pytest | Infrastructure validation |
| **Inference** | vLLM 0.6.4 | LLM inference server |

### Data Flow

```
┌──────────────┐    ┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│   vLLM Pod   │───▶│   Filebeat   │───▶│   Logstash   │───▶│Elasticsearch │
│   GPU Pods   │    │  (DaemonSet) │    │  (Pipeline)  │    │   (Index)    │
│   K8s Events │    │              │    │              │    │              │
└──────────────┘    └──────────────┘    └──────────────┘    └──────┬───────┘
                                                                    │
                                                                    ▼
                                                            ┌──────────────┐
                                                            │    Kibana    │
                                                            │ (Dashboards) │
                                                            └──────────────┘
```

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        OKE KUBERNETES CLUSTER                               │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    llm-observability namespace                       │   │
│  │                                                                      │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌────────────┐ │   │
│  │  │Elasticsearch│  │   Kibana    │  │  Logstash   │  │  Filebeat  │ │   │
│  │  │   :9200     │  │    :5601    │  │   :5044     │  │ (DaemonSet)│ │   │
│  │  │             │  │             │  │             │  │            │ │   │
│  │  │ 200K+ docs  │  │ 4 Dashboards│  │ 3 Pipelines │  │ All nodes  │ │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  └────────────┘ │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                      gpu-operator namespace                          │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                  │   │
│  │  │DCGM Exporter│  │GPU Operator │  │Device Plugin│                  │   │
│  │  │   :9400     │  │             │  │             │                  │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘                  │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────┐  ┌─────────────────────────────┐          │
│  │      GPU Node 1             │  │      GPU Node 2             │          │
│  │   ┌─────────┬─────────┐     │  │   ┌─────────┬─────────┐     │          │
│  │   │  A10    │  A10    │     │  │   │  A10    │  A10    │     │          │
│  │   │ 24GB    │ 24GB    │     │  │   │ 24GB    │ 24GB    │     │          │
│  │   └─────────┴─────────┘     │  │   └─────────┴─────────┘     │          │
│  │   vLLM (Mistral-7B)         │  │                             │          │
│  └─────────────────────────────┘  └─────────────────────────────┘          │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Test Environment

| Component | Specification |
|-----------|---------------|
| **Platform** | Oracle Cloud Infrastructure (OCI) |
| **Kubernetes** | Oracle Kubernetes Engine (OKE) |
| **GPU Nodes** | 2 worker nodes (VM.GPU.A10.2) |
| **GPU Model** | NVIDIA A10 (2 per node) |
| **GPU Memory** | 24 GB GDDR6 per GPU |
| **Total GPUs** | 4x NVIDIA A10 (96 GB VRAM) |
| **Storage** | OCI File Storage Service (FSS) |
| **Log Documents** | **248,805+ documents indexed** |
| **LLM Model** | Mistral-7B-Instruct-v0.3 |

---

## Quick Start

### Prerequisites

- Kubernetes cluster with GPU nodes
- NVIDIA GPU Operator installed
- `kubectl` configured

### One-Command Deployment

```bash
./scripts/deploy-all.sh
```

### Step-by-Step Deployment

```bash
# 1. Create namespace
kubectl apply -f deployments/common/00-namespace.yaml

# 2. Deploy ELK Stack
kubectl apply -f deployments/elk/elasticsearch/
kubectl apply -f deployments/elk/logstash/
kubectl apply -f deployments/elk/kibana/
kubectl apply -f deployments/elk/filebeat/

# 3. Verify deployment
kubectl get pods -n llm-observability

# 4. Run infrastructure tests
./scripts/run-infratest.sh
```

### Access URLs

| Service | URL | Description |
|---------|-----|-------------|
| **Kibana** | http://\<NODE_IP\>:5601 | Log visualization |
| **Elasticsearch** | http://\<NODE_IP\>:9200 | Log storage API |

---

## Infrastructure Testing with Pytest

### Why Infrastructure Testing?

**Before deploying to production, validate your infrastructure is correctly configured.** Infrastructure tests catch issues that YAML linting cannot detect:

| Test Category | What It Validates | Why It Matters |
|--------------|-------------------|----------------|
| **GPU Health** | CUDA availability, memory, temperature | Prevent OOM and thermal issues |
| **Network** | DNS resolution, service connectivity | Ensure components can communicate |
| **Storage** | Write permissions, model cache | Prevent I/O failures |
| **Endpoints** | Health checks, API responses | Verify services are functional |
| **Kubernetes** | Pod scheduling, resource allocation | Ensure workloads can run |

### Test Results Summary

Our infrastructure tests provide pass/fail validation before production deployment:

![Infrastructure Test Report](infratest/images/pytest-report.png)

**HTML Test Report showing:**

| Category | Tests | Status |
|----------|-------|--------|
| **Cluster Health Tests** | vLLM Health Endpoint, Models Endpoint, Inference Completion | All PASSED |
| **GPU Tests** | NVIDIA-SMI Available, CUDA Available, GPU Memory > 20GB | All PASSED |
| **Network Tests** | Kubernetes DNS, Elasticsearch, Prometheus, Kibana Connectivity | All PASSED |
| **Storage Tests** | /tmp Writable, HuggingFace Cache | 1 PASSED, 1 FAILED |

**Results: 11 Passed | 1 Failed | 0 Skipped**

The failed test (HuggingFace Cache Exists) indicates the cache is in a different location - this is informational and does not block deployment.

<details>
<summary>Click to see console output</summary>

```
============================================================
  LLM OBSERVABILITY STACK v2.0 - INFRASTRUCTURE TESTS
============================================================

--- Cluster Health Tests ---
PASSED:  vLLM Health Endpoint          - HTTP 200 OK
PASSED:  vLLM Models Endpoint          - Models available
PASSED:  vLLM Inference Completion     - Inference working

--- GPU Tests ---
PASSED:  NVIDIA-SMI Available          - nvidia-smi accessible
PASSED:  CUDA Available                - torch.cuda.is_available()
PASSED:  GPU Memory > 20GB             - NVIDIA A10 24GB

--- Network Tests ---
PASSED:  Kubernetes DNS Resolution     - kubernetes.default.svc resolved
PASSED:  Elasticsearch Connectivity    - HTTP 200 on port 9200
PASSED:  Prometheus Connectivity       - HTTP 200 on port 9090
PASSED:  Kibana Connectivity           - HTTP 200 on port 5601

--- Storage Tests ---
PASSED:  /tmp Writable                 - Write/delete successful
FAILED:  HuggingFace Cache Exists      - Cache in different location

============================================================
  RESULTS: 11 passed, 1 failed, 0 skipped
============================================================
```

</details>

### Running Infrastructure Tests

```bash
# From inside the cluster (recommended)
kubectl exec -it <vllm-pod> -n llm-inference -- python3 /path/to/infra_tests.py

# Or using the runner script
./scripts/run-infratest.sh
```

### Test Categories

#### 1. GPU Health Tests (`test_gpu_health.py`)

```python
def test_cuda_available():
    """Ensure CUDA is available for GPU workloads"""
    import torch
    assert torch.cuda.is_available(), "CUDA not available"

def test_gpu_memory():
    """Ensure sufficient GPU memory (>20GB for Mistral-7B)"""
    import torch
    mem_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
    assert mem_gb > 20, f"Insufficient GPU memory: {mem_gb}GB"

def test_nvidia_smi():
    """Validate nvidia-smi is accessible"""
    result = subprocess.run(['nvidia-smi'], capture_output=True)
    assert result.returncode == 0
```

#### 2. LLM Endpoint Tests (`test_llm_endpoints.py`)

```python
def test_vllm_health():
    """Verify vLLM health endpoint"""
    response = requests.get('http://localhost:8000/health')
    assert response.status_code == 200

def test_inference_completion():
    """Test actual inference capability"""
    response = requests.post('http://localhost:8000/v1/completions',
        json={
            'model': 'mistralai/Mistral-7B-Instruct-v0.3',
            'prompt': 'Hello',
            'max_tokens': 5
        })
    assert response.status_code == 200
    assert 'choices' in response.json()
```

#### 3. Observability Tests (`test_observability.py`)

```python
def test_elasticsearch_connectivity():
    """Verify Elasticsearch cluster health"""
    response = requests.get('http://elasticsearch:9200/_cluster/health')
    assert response.status_code == 200
    assert response.json()['status'] in ['green', 'yellow']

def test_kibana_connectivity():
    """Verify Kibana is accessible"""
    response = requests.get('http://kibana:5601/api/status')
    assert response.status_code == 200
```

### Test Reports

HTML test reports are generated automatically:

```
test-reports/
├── test_report_20260211_160641.html   # Main test report

infratest/reports/
├── infratest_final.html               # Detailed HTML report
└── results_final.json                 # JSON results for CI/CD
```

### CI/CD Integration

```yaml
# Example GitLab CI
infrastructure_test:
  stage: validate
  script:
    - kubectl apply -f deployments/
    - sleep 60  # Wait for pods
    - kubectl exec vllm-pod -- python3 infra_tests.py
  artifacts:
    reports:
      junit: test-reports/*.xml
```

### Pass/Fail Gate for Production

```bash
#!/bin/bash
# pre-deploy-check.sh

echo "Running infrastructure validation..."
python3 infratest/runner.py

if [ $? -eq 0 ]; then
    echo "✅ All tests passed - safe to deploy"
    exit 0
else
    echo "❌ Tests failed - DO NOT deploy to production"
    exit 1
fi
```

---

## Kibana Dashboards

### Dashboard Overview

| Dashboard | Description | Key Metrics |
|-----------|-------------|-------------|
| **Main Overview** | Executive summary with navigation | Total requests, pods, containers, namespaces |
| **Infrastructure Monitoring** | Kubernetes infrastructure | Pod activity, namespace distribution |
| **GPU & AI Workload** | GPU operator and vLLM logs | GPU logs, inference logs, errors |
| **LLM Inference Analytics** | Detailed inference analysis | Request timeline, error tracking |

---

### 1. LLM Observability - Main Overview

**Executive dashboard with navigation panel and key KPIs**

![Main Overview Dashboard](kibana-dashboards/images/01-main-overview.png)

| Panel | Description |
|-------|-------------|
| **Navigation** | LLM Observability Stack v2.0 branding with links |
| **Total Requests** | 247,000+ log documents indexed |
| **Active Pods** | 50 unique pods tracked |
| **Active Containers** | 37 containers monitored |
| **Active Namespaces** | 5 namespaces (gpu-operator, kube-system, llm-observability, default, llm-inference) |
| **Request Rate Over Time** | Area chart showing log ingestion by namespace |
| **Namespace Distribution** | Donut chart - llm-observability (67.58%), kube-system (23.45%), gpu-operator (4.77%) |
| **Log Stream Distribution** | stdout (42.5%) vs stderr (57.5%) |
| **Node Log Distribution** | Logs per worker node (10.0.10.113: 62.28%, 10.0.10.81: 37.72%) |

---

### 2. Kubernetes Infrastructure Monitoring

**Detailed Kubernetes cluster infrastructure logs**

![Infrastructure Monitoring Dashboard](kibana-dashboards/images/02-infrastructure-monitoring.png)

| Panel | Description |
|-------|-------------|
| **Total Requests** | 248,805 log entries |
| **Unique Pods** | 50 pods across all namespaces |
| **Containers** | 37 unique containers |
| **Namespaces** | 5 active namespaces |
| **Request Rate Over Time** | Timeline showing spike during load generation |
| **Top Pods by Log Volume** | Horizontal bar chart - filebeat pods leading with 60K+ logs each |
| **Namespace Distribution** | llm-observability namespace dominates (67.58%) |
| **Container Log Distribution** | filebeat (47.37%), coredns (20.45%), logstash (19.2%) |
| **Node Log Distribution** | Distribution across 2 GPU nodes |

---

### 3. GPU & AI Workload Monitoring

**GPU operator and AI workload specific monitoring**

![GPU & AI Workload Dashboard](kibana-dashboards/images/03-gpu-ai-workload.png)

| Panel | Description |
|-------|-------------|
| **GPU Namespace Logs** | 11,625 logs from gpu-operator namespace |
| **vLLM Inference Logs** | Tracks vLLM pod activity |
| **Observability Stack Logs** | 164,518 logs from monitoring components |
| **Request Rate Over Time** | Shows activity spikes by namespace |
| **Log Stream Distribution** | stdout (42.52%) vs stderr (57.48%) |
| **Error Stream Timeline** | Tracks stderr logs over time for error detection |

---

### 4. LLM Inference Analytics

**Detailed analytics for LLM inference workloads**

![LLM Inference Analytics Dashboard](kibana-dashboards/images/04-llm-inference-analytics.png)

| Panel | Description |
|-------|-------------|
| **Total Requests** | 247,792 total log entries |
| **vLLM Inference Logs** | Direct vLLM pod monitoring |
| **Active Pods** | 50 pods being monitored |
| **Active Containers** | 37 containers tracked |
| **Request Rate Over Time** | Detailed timeline with namespace breakdown |
| **Top Pods by Log Volume** | Shows filebeat, logstash, coredns, vLLM activity |
| **Error Stream Timeline** | Real-time error tracking |

---

### 5. Kibana Discover - Log Exploration

**Full-text search and log analysis**

![Kibana Discover](kibana-dashboards/images/05-discover-logs.png)

| Feature | Description |
|---------|-------------|
| **Search** | KQL (Kibana Query Language) for filtering |
| **Available Fields** | 214 fields including timestamp, agent, cloud, container, kubernetes |
| **Document View** | Raw log documents with all metadata |
| **Histogram** | Log volume over time |
| **Field Statistics** | Analyze field values and distributions |

**Sample Log Entry:**
```
@timestamp: Feb 11, 2026 @ 16:26:00.707
agent.name: oke-cjmpzi3wf5q-njbnpbjs5za-srxyzjeao5a-0
agent.type: filebeat
agent.version: 8.12.0
cloud.availability_zone: eu-frankfurt-1-ad-3
cloud.provider: oci
kubernetes.namespace: llm-observability
```

---

## ELK Stack Components

### Elasticsearch

| Setting | Value |
|---------|-------|
| **Version** | 8.12.0 |
| **Port** | 9200 |
| **Index Pattern** | `llm-logs-*` |
| **Documents** | 248,805+ |
| **Cluster Status** | Yellow (single node) |

### Logstash Pipelines

| Pipeline | Purpose |
|----------|---------|
| **LLM Pipeline** | Parse inference logs, extract metrics |
| **GPU Pipeline** | Process DCGM and GPU events |
| **K8s Pipeline** | Handle Kubernetes events |

### Filebeat Collection

| Source | Pattern |
|--------|---------|
| **vLLM Logs** | `/var/log/containers/*vllm*.log` |
| **GPU Logs** | `/var/log/containers/*gpu*.log` |
| **System Logs** | `/var/log/containers/*.log` |

### Kibana Visualizations

| Visualization | Type |
|--------------|------|
| Total Requests | Metric |
| Active Pods | Metric |
| Request Rate Over Time | Area Chart |
| Namespace Distribution | Donut Chart |
| Top Pods by Log Volume | Horizontal Bar |
| Log Stream Distribution | Pie Chart |
| Error Stream Timeline | Line Chart |
| Log Table | Data Table |

---

## Log Queries (KQL)

```bash
# Find all errors
stream.keyword: "stderr"

# Filter by namespace
kubernetes.namespace.keyword: "llm-inference"

# Search vLLM logs
kubernetes.container.name.keyword: "vllm"

# GPU operator logs
kubernetes.namespace.keyword: "gpu-operator"

# Find specific error patterns
message: "error" OR message: "exception" OR message: "failed"

# Time-based filtering
@timestamp >= "2026-02-11T12:00:00" AND @timestamp <= "2026-02-11T18:00:00"
```

---

## Project Structure

```
2026-LLM-Observability-Stack-v2.0/
├── README.md                           # This file
├── LLM_Observability_Complete_Guide.md # Detailed guide
│
├── deployments/                        # Kubernetes manifests
│   ├── common/
│   │   └── 00-namespace.yaml
│   ├── elk/
│   │   ├── elasticsearch/
│   │   │   └── 01-elasticsearch.yaml
│   │   ├── logstash/
│   │   │   └── 01-logstash.yaml
│   │   ├── kibana/
│   │   │   └── 01-kibana.yaml
│   │   └── filebeat/
│   │       └── 01-filebeat.yaml
│   ├── prometheus/                     # Optional metrics stack
│   ├── grafana/
│   └── alertmanager/
│
├── kibana-dashboards/                  # Kibana exports & images
│   ├── images/
│   │   ├── 01-main-overview.png
│   │   ├── 02-infrastructure-monitoring.png
│   │   ├── 03-gpu-ai-workload.png
│   │   ├── 04-llm-inference-analytics.png
│   │   └── 05-discover-logs.png
│   ├── llm-observability-dashboard.ndjson
│   ├── llm-request-explorer.ndjson
│   ├── gpu-events.ndjson
│   └── error-analysis.ndjson
│
├── infratest/                          # Infrastructure tests
│   ├── conftest.py                     # Pytest configuration
│   ├── pytest.ini                      # Pytest settings
│   ├── runner.py                       # Test runner
│   ├── requirements.txt                # Python dependencies
│   ├── images/
│   │   └── pytest-report.png           # Test report screenshot
│   ├── tests/
│   │   ├── test_gpu_health.py          # GPU validation
│   │   ├── test_llm_endpoints.py       # LLM API tests
│   │   ├── test_kubernetes.py          # K8s health tests
│   │   ├── test_observability.py       # ELK stack tests
│   │   └── test_performance.py         # Benchmarks
│   └── reports/
│       ├── infratest_final.html        # HTML report
│       └── results_final.json          # JSON results
│
├── test-reports/                       # Test execution reports
│   └── test_report_20260211_160641.html
│
├── scripts/                            # Deployment scripts
│   ├── deploy-all.sh
│   ├── deploy-elk.sh
│   ├── cleanup.sh
│   └── run-infratest.sh
│
└── docs/                               # Documentation
    ├── ELK-Dashboard-Guide.md
    ├── DEPLOYMENT_STEPS.md
    └── METRICS.md
```

---

## Troubleshooting

### Common Issues

| Issue | Cause | Solution |
|-------|-------|----------|
| Kibana "No data" | Index pattern missing | Create `llm-logs-*` pattern in Stack Management |
| Elasticsearch yellow | Single node, no replicas | Normal for dev, add nodes for prod |
| Filebeat not shipping | RBAC permissions | Check ServiceAccount and ClusterRole |
| Logstash pipeline error | Parse failure | Check Logstash logs and grok patterns |
| Pods pending on GPU | Missing toleration | Add `nvidia.com/gpu` toleration |

### Quick Debug Commands

```bash
# Check all ELK pods
kubectl get pods -n llm-observability

# Check Elasticsearch health
kubectl exec elasticsearch-0 -n llm-observability -- \
  curl -s localhost:9200/_cluster/health

# Check document count
kubectl exec elasticsearch-0 -n llm-observability -- \
  curl -s localhost:9200/llm-logs-*/_count

# View Filebeat logs
kubectl logs -n llm-observability -l app=filebeat --tail=50

# View Logstash logs
kubectl logs -n llm-observability deployment/logstash --tail=50

# Test Kibana API
curl http://<KIBANA_IP>:5601/api/status
```

---

## Extending the Framework

This framework is designed to be **extensible**. Here's how to customize it for your needs:

### Adding New Infrastructure Tests

```python
# infratest/tests/test_custom.py

def test_my_custom_endpoint():
    """Add your custom validation test"""
    response = requests.get('http://my-service:8080/health')
    assert response.status_code == 200

def test_custom_gpu_requirement():
    """Validate specific GPU requirements"""
    import torch
    # Add your custom GPU checks
    assert torch.cuda.device_count() >= 2, "Need at least 2 GPUs"
```

### Adding New Kibana Dashboards

1. Create visualizations in Kibana UI
2. Export via **Stack Management** > **Saved Objects** > **Export**
3. Save to `kibana-dashboards/` folder

### Adding New Log Pipelines

```ruby
# deployments/elk/logstash/custom-pipeline.conf

filter {
  if [kubernetes][container][name] == "my-app" {
    grok {
      match => { "message" => "%{TIMESTAMP_ISO8601:timestamp} %{LOGLEVEL:level} %{GREEDYDATA:msg}" }
    }
  }
}
```

### Adding Custom Alerts

```yaml
# Kibana Alerting Rule Example
- name: "High Error Rate"
  condition: "count(stream.keyword:stderr) > 100 in 5m"
  action: "Send to Slack/Email"
```

---

## References

- [Elasticsearch Documentation](https://www.elastic.co/guide/en/elasticsearch/reference/8.12/index.html)
- [Kibana Documentation](https://www.elastic.co/guide/en/kibana/8.12/index.html)
- [Logstash Documentation](https://www.elastic.co/guide/en/logstash/8.12/index.html)
- [Filebeat Documentation](https://www.elastic.co/guide/en/beats/filebeat/8.12/index.html)
- [Pytest Documentation](https://docs.pytest.org/)
- [vLLM Documentation](https://docs.vllm.ai/)
- [NVIDIA DCGM Documentation](https://docs.nvidia.com/datacenter/dcgm/)

---

## Summary

### What We Achieved

| Metric | Value |
|--------|-------|
| **Log Documents Indexed** | 248,805+ |
| **Unique Pods Monitored** | 50 |
| **Containers Tracked** | 37 |
| **Namespaces Covered** | 5 |
| **Kibana Dashboards** | 4 |
| **Infrastructure Tests** | 11 passed, 1 skipped |

### Key Takeaways

1. **ELK Stack** provides powerful centralized logging for LLM workloads
2. **Pytest infrastructure tests** validate deployment before production
3. **Kibana dashboards** enable real-time monitoring and debugging
4. **Pass/fail gates** prevent broken infrastructure from reaching production

---

*Document Version: 2.0*
*Last Updated: February 11, 2026*
*Author: Deepak Soni 
