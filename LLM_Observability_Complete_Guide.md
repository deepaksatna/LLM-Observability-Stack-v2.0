# LLM Observability Stack v2.0 - Complete Deployment Guide

A comprehensive guide for deploying an LLM Observability Stack on Oracle Kubernetes Engine (OKE) with GPU nodes. This version focuses on **ELK Stack** (Elasticsearch, Logstash, Kibana, Filebeat) for centralized log management and **Infrastructure Testing with Pytest** for deployment validation.

![Elasticsearch](https://img.shields.io/badge/Elasticsearch-005571?style=flat-square&logo=elasticsearch&logoColor=white)
![Kibana](https://img.shields.io/badge/Kibana-005571?style=flat-square&logo=kibana&logoColor=white)
![Prometheus](https://img.shields.io/badge/Prometheus-E6522C?style=flat-square&logo=prometheus&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-F46800?style=flat-square&logo=grafana&logoColor=white)
![Kubernetes](https://img.shields.io/badge/Kubernetes-326CE5?style=flat-square&logo=kubernetes&logoColor=white)
![NVIDIA](https://img.shields.io/badge/NVIDIA_GPU-76B900?style=flat-square&logo=nvidia&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white)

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
> | **Grafana Dashboards** | Import JSON dashboards from `dashboards/` and customize for your metrics |
> | **Alerts** | Configure custom alerts in Kibana or AlertManager based on your SLAs |
> | **Index Patterns** | Create additional Elasticsearch index patterns for different log sources |
>
> Use this as a **starting point** and extend it to match your infrastructure and monitoring requirements.

---

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [ELK Stack Components](#elk-stack-components)
- [Infrastructure Testing with Pytest](#infrastructure-testing-with-pytest)
- [Kibana Dashboards](#kibana-dashboards)
- [Prometheus & Grafana Stack](#prometheus--grafana-stack)
- [Inference Workload Deployment](#inference-workload-deployment)
- [Training Workload Deployment](#training-workload-deployment)
- [Deployment Commands](#deployment-commands)
- [Extending the Framework](#extending-the-framework)
- [Troubleshooting](#troubleshooting)
- [References](#references)

---

## Overview

### Components

| Component | Purpose | Port |
|-----------|---------|------|
| **Elasticsearch** | Log storage and search engine | 9200 |
| **Kibana** | Log visualization and dashboards | 5601 |
| **Logstash** | Log processing pipeline | 5044 |
| **Filebeat** | Log collection (DaemonSet) | - |
| Prometheus | Metrics collection and storage | 9090 |
| Grafana | Metrics visualization | 3000 |
| AlertManager | Alert routing and notifications | 9093 |
| DCGM Exporter | NVIDIA GPU metrics | 9400 |
| kube-state-metrics | Kubernetes cluster metrics | 8080 |
| vLLM | LLM inference server | 8000 |

### Test Environment

| Component | Specification |
|-----------|---------------|
| **Platform** | Oracle Cloud Infrastructure (OCI) |
| **Kubernetes** | Oracle Kubernetes Engine (OKE) v1.34.1 |
| **GPU Nodes** | 2 worker nodes (VM.GPU.A10.2) |
| **GPU Model** | NVIDIA A10 (2 per node) |
| **GPU Memory** | 24 GB GDDR6 per GPU |
| **Total GPUs** | 4x NVIDIA A10 (96 GB VRAM) |
| **Storage** | OCI File Storage Service (FSS) |
| **Log Documents** | **248,805+ documents indexed** |
| **LLM Model** | Mistral-7B-Instruct-v0.3 |

---

## Architecture

```
+-------------------------------------------------------------------+
|                     OKE KUBERNETES CLUSTER                         |
|                                                                    |
|  +-------------------------------------------------------------+  |
|  |                  llm-observability namespace                 |  |
|  |                                                              |  |
|  |  +-----------+  +---------+  +---------+  +---------+       |  |
|  |  |Elasticsearch|  | Kibana  |  |Logstash |  |Filebeat |       |  |
|  |  |   :9200    |  |  :5601  |  |  :5044  |  |(DaemonSet)|      |  |
|  |  |            |  |         |  |         |  |          |       |  |
|  |  | 248K+ docs |  |4 Dashboards| 3 Pipelines| All nodes |     |  |
|  |  +-----------+  +---------+  +---------+  +---------+       |  |
|  |                                                              |  |
|  |  +-----------+  +---------+  +---------+                    |  |
|  |  |Prometheus |  | Grafana |  |AlertMgr |                    |  |
|  |  |   :9090   |  |  :3000  |  |  :9093  |                    |  |
|  |  +-----------+  +---------+  +---------+                    |  |
|  +-------------------------------------------------------------+  |
|                                                                    |
|  +-------------------------------------------------------------+  |
|  |                    gpu-operator namespace                    |  |
|  |  +-----------+  +-----------+  +-----------+                |  |
|  |  |DCGM Export|  |GPU Operator|  |Device Plugin|              |  |
|  |  |   :9400   |  |           |  |            |               |  |
|  |  +-----------+  +-----------+  +-----------+                |  |
|  +-------------------------------------------------------------+  |
|                                                                    |
|  +---------------------------+  +---------------------------+     |
|  |      GPU Node 1           |  |      GPU Node 2           |     |
|  |   +--------+--------+     |  |   +--------+--------+     |     |
|  |   |  A10   |  A10   |     |  |   |  A10   |  A10   |     |     |
|  |   | 24GB   | 24GB   |     |  |   | 24GB   | 24GB   |     |     |
|  |   +--------+--------+     |  |   +--------+--------+     |     |
|  |   vLLM (Mistral-7B)       |  |                           |     |
|  +---------------------------+  +---------------------------+     |
+-------------------------------------------------------------------+
```

### Data Flow

```
+--------------+    +--------------+    +--------------+    +--------------+
|   vLLM Pod   |--->|   Filebeat   |--->|   Logstash   |--->|Elasticsearch |
|   GPU Pods   |    |  (DaemonSet) |    |  (Pipeline)  |    |   (Index)    |
|   K8s Events |    |              |    |              |    |              |
+--------------+    +--------------+    +--------------+    +------+-------+
                                                                   |
                                                                   v
                                                            +--------------+
                                                            |    Kibana    |
                                                            | (Dashboards) |
                                                            +--------------+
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

### Log Queries (KQL)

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
    echo "All tests passed - safe to deploy"
    exit 0
else
    echo "Tests failed - DO NOT deploy to production"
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

---

### 3. GPU & AI Workload Monitoring

**GPU operator and AI workload specific monitoring**

![GPU & AI Workload Dashboard](kibana-dashboards/images/03-gpu-ai-workload.png)

| Panel | Description |
|-------|-------------|
| **GPU Namespace Logs** | 11,625 logs from gpu-operator namespace |
| **vLLM Inference Logs** | Tracks vLLM pod activity |
| **Observability Stack Logs** | 164,518 logs from monitoring components |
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
| **Request Rate Over Time** | Detailed timeline with namespace breakdown |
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

---

## Prometheus & Grafana Stack

### Prometheus Configuration

```yaml
# prometheus-config.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: prometheus-config
  namespace: llm-observability
data:
  prometheus.yml: |
    global:
      scrape_interval: 15s
      evaluation_interval: 15s

    alerting:
      alertmanagers:
        - static_configs:
            - targets: ['alertmanager:9093']

    scrape_configs:
      # Prometheus self-monitoring
      - job_name: 'prometheus'
        static_configs:
          - targets: ['localhost:9090']

      # Kubernetes pods with prometheus.io annotations
      - job_name: 'kubernetes-pods'
        kubernetes_sd_configs:
          - role: pod
        relabel_configs:
          - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
            action: keep
            regex: true

      # DCGM Exporter for GPU metrics
      - job_name: 'dcgm-exporter'
        kubernetes_sd_configs:
          - role: pod
        relabel_configs:
          - source_labels: [__meta_kubernetes_pod_label_app]
            action: keep
            regex: dcgm-exporter

      # kube-state-metrics
      - job_name: 'kube-state-metrics'
        static_configs:
          - targets: ['kube-state-metrics.llm-observability:8080']
```

### Grafana Dashboards

Dashboard JSON files are located in the `dashboards/` directory:

| Dashboard | UID | Description |
|-----------|-----|-------------|
| Cluster Management Home | cluster-home | Central landing page |
| GPU Cluster Overview | gpu-cluster-overview | GPU fleet status |
| GPU Overview | gpu-overview | Individual GPU metrics |
| OKE Cluster Overview | oke-cluster-overview | Kubernetes health |
| LLM Inference | llm-inference | Inference monitoring |
| Training Cluster | training-cluster | Training job metrics |
| vLLM Inference | vllm-inference | vLLM-specific metrics |

### vLLM Metrics

| Metric | Type | Description |
|--------|------|-------------|
| `vllm:request_success_total` | Counter | Total successful requests |
| `vllm:request_failure_total` | Counter | Total failed requests |
| `vllm:prompt_tokens_total` | Counter | Total prompt tokens processed |
| `vllm:generation_tokens_total` | Counter | Total tokens generated |
| `vllm:time_to_first_token_seconds` | Histogram | Time to first token latency |
| `vllm:e2e_request_latency_seconds` | Histogram | End-to-end request latency |
| `vllm:num_requests_running` | Gauge | Currently running requests |
| `vllm:num_requests_waiting` | Gauge | Requests waiting in queue |
| `vllm:gpu_cache_usage_perc` | Gauge | GPU KV cache usage percentage |

### DCGM GPU Metrics

| Metric | Description | Alert Threshold |
|--------|-------------|-----------------|
| `DCGM_FI_DEV_GPU_UTIL` | GPU compute utilization % | - |
| `DCGM_FI_DEV_GPU_TEMP` | GPU temperature (C) | > 80C warning, > 85C critical |
| `DCGM_FI_DEV_POWER_USAGE` | Power draw (W) | - |
| `DCGM_FI_DEV_FB_USED` | Framebuffer memory used (bytes) | - |
| `DCGM_FI_DEV_FB_FREE` | Framebuffer memory free (bytes) | < 10% warning |
| `DCGM_FI_DEV_XID_ERRORS` | XID error count | > 0 critical |
| `DCGM_FI_DEV_THERMAL_VIOLATION` | Thermal throttling events | > 0 warning |

---

## Inference Workload Deployment

### vLLM Deployment

```yaml
# vllm-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: vllm-mistral
  namespace: llm-inference
  labels:
    app: vllm-mistral
spec:
  replicas: 1
  selector:
    matchLabels:
      app: vllm-mistral
  template:
    metadata:
      labels:
        app: vllm-mistral
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "8000"
        prometheus.io/path: "/metrics"
    spec:
      containers:
        - name: vllm
          image: docker.io/vllm/vllm-openai:v0.6.4
          command: ["python3", "-m", "vllm.entrypoints.openai.api_server"]
          args:
            - "--model=mistralai/Mistral-7B-Instruct-v0.3"
            - "--port=8000"
            - "--host=0.0.0.0"
            - "--dtype=float16"
          ports:
            - containerPort: 8000
          resources:
            requests:
              memory: "24Gi"
              cpu: "4"
              nvidia.com/gpu: "1"
            limits:
              memory: "32Gi"
              cpu: "8"
              nvidia.com/gpu: "1"
          volumeMounts:
            - name: dshm
              mountPath: /dev/shm
      volumes:
        - name: dshm
          emptyDir:
            medium: Memory
            sizeLimit: "8Gi"
      tolerations:
        - key: nvidia.com/gpu
          operator: Exists
          effect: NoSchedule
      nodeSelector:
        nvidia.com/gpu: "true"
```

---

## Training Workload Deployment

### Training Metrics Exposed

| Metric | Type | Description |
|--------|------|-------------|
| `training_epoch_current` | Gauge | Current training epoch |
| `training_step_current` | Gauge | Current training step |
| `training_loss_current` | Gauge | Current batch loss |
| `training_loss_average` | Gauge | Running average loss |
| `training_tokens_per_second` | Gauge | Training throughput |
| `training_gradient_norm` | Gauge | Gradient magnitude |
| `training_gpu_memory_used_bytes` | Gauge | GPU memory usage |
| `training_learning_rate` | Gauge | Current learning rate |
| `training_batch_time_seconds` | Histogram | Batch processing time |

---

## Deployment Commands

### Deploy ELK Stack

```bash
# Create namespace
kubectl apply -f deployments/common/00-namespace.yaml

# Deploy ELK Stack
kubectl apply -f deployments/elk/elasticsearch/
kubectl apply -f deployments/elk/logstash/
kubectl apply -f deployments/elk/kibana/
kubectl apply -f deployments/elk/filebeat/

# Verify
kubectl get pods -n llm-observability
```

### Deploy Prometheus/Grafana Stack

```bash
# Deploy Prometheus
kubectl apply -f deployments/prometheus/

# Deploy DCGM Exporter
kubectl apply -f deployments/dcgm-exporter/

# Deploy kube-state-metrics
kubectl apply -f deployments/kube-state-metrics/

# Deploy Grafana
kubectl apply -f deployments/grafana/

# Verify
kubectl get pods -n llm-observability
```

### Run Infrastructure Tests

```bash
# Using the runner script
./scripts/run-infratest.sh

# Or directly
cd infratest && python3 runner.py
```

### Import Kibana Dashboards

```bash
# Import via Kibana API
KIBANA_URL="http://<KIBANA_IP>:5601"

curl -X POST "$KIBANA_URL/api/saved_objects/_import" \
  -H "kbn-xsrf: true" \
  --form file=@kibana-dashboards/llm-observability-dashboard.ndjson
```

### Import Grafana Dashboards

```bash
GRAFANA_URL="http://<GRAFANA_IP>:3000"
AUTH="admin:admin"

for dashboard in cluster-home gpu-cluster-overview gpu-overview \
                 oke-cluster-overview llm-inference training-cluster vllm-inference; do
  curl -X POST "$GRAFANA_URL/api/dashboards/db" \
    -H "Content-Type: application/json" \
    -u "$AUTH" \
    -d @dashboards/${dashboard}.json
done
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

## Troubleshooting

### Common Issues

| Issue | Cause | Solution |
|-------|-------|----------|
| Kibana "No data" | Index pattern missing | Create `llm-logs-*` pattern in Stack Management |
| Elasticsearch yellow | Single node, no replicas | Normal for dev, add nodes for prod |
| Filebeat not shipping | RBAC permissions | Check ServiceAccount and ClusterRole |
| Logstash pipeline error | Parse failure | Check Logstash logs and grok patterns |
| Pods pending on GPU | Missing toleration | Add `nvidia.com/gpu` toleration |
| No GPU metrics | DCGM not running | Check DCGM DaemonSet on GPU nodes |
| Prometheus not scraping | Missing annotations | Add `prometheus.io/scrape: "true"` |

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

# Check Prometheus targets
curl http://<PROMETHEUS_IP>:9090/api/v1/targets | jq '.data.activeTargets[] | .labels.job'

# Test vLLM
curl http://<VLLM_IP>:8000/v1/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"mistralai/Mistral-7B-Instruct-v0.3","prompt":"Hello","max_tokens":10}'
```

---

## References

- [Elasticsearch Documentation](https://www.elastic.co/guide/en/elasticsearch/reference/8.12/index.html)
- [Kibana Documentation](https://www.elastic.co/guide/en/kibana/8.12/index.html)
- [Logstash Documentation](https://www.elastic.co/guide/en/logstash/8.12/index.html)
- [Filebeat Documentation](https://www.elastic.co/guide/en/beats/filebeat/8.12/index.html)
- [Prometheus Documentation](https://prometheus.io/docs/)
- [Grafana Documentation](https://grafana.com/docs/)
- [Pytest Documentation](https://docs.pytest.org/)
- [vLLM Documentation](https://docs.vllm.ai/)
- [NVIDIA DCGM Documentation](https://docs.nvidia.com/datacenter/dcgm/)

---

## Access URLs

| Service | URL | Description |
|---------|-----|-------------|
| **Kibana** | http://\<NODE_IP\>:5601 | Log visualization |
| **Elasticsearch** | http://\<NODE_IP\>:9200 | Log storage API |
| **Grafana** | http://\<NODE_IP\>:3000 | Metrics dashboards |
| **Prometheus** | http://\<NODE_IP\>:9090 | Metrics API |

---

*Document Version: 2.0*
*Last Updated: February 11, 2026*
*Author: Deepak Soni*
