# LLM Observability Stack v2.0 - ELK Dashboard & Reports Guide
**Author:** Deepak Soni
**Date:** February 2026

## Access Information

| Service | URL | Credentials |
|---------|-----|-------------|
| Kibana | http://130.162.242.41:5601 | No auth (development) |
| Elasticsearch | http://elasticsearch.llm-observability.svc:9200 | Internal only |
| Grafana | http://10.0.10.113:30030 | admin / admin |
| Prometheus | http://10.0.10.113:30090 | No auth |

---

## Kibana Dashboard Guide

### 1. Initial Setup

1. **Access Kibana**: Navigate to http://130.162.242.41:5601
2. **Create Index Pattern**:
   - Go to **Stack Management** > **Index Patterns**
   - Click **Create index pattern**
   - Pattern: `llm-logs-*` (for LLM inference logs)
   - Pattern: `gpu-events-*` (for GPU events)
   - Pattern: `k8s-events-*` (for Kubernetes events)
   - Select `@timestamp` as time field

### 2. Pre-built Dashboards

#### Dashboard URLs

| Dashboard | URL |
|-----------|-----|
| Main Overview | http://130.162.242.41:5601/app/dashboards#/view/main-overview |
| Infrastructure | http://130.162.242.41:5601/app/dashboards#/view/infra-dashboard |
| GPU & AI | http://130.162.242.41:5601/app/dashboards#/view/gpu-dashboard |
| LLM Inference | http://130.162.242.41:5601/app/dashboards#/view/llm-dashboard |

#### 1. LLM Observability - Main Overview
Primary dashboard providing a comprehensive view of the entire observability stack.

**Panels included:**
- Navigation panel with quick links
- KPI metrics: Total Requests, Active Pods, Containers, Namespaces
- Request Rate Over Time (area chart by namespace)
- Namespace Distribution (donut chart)
- Stream Distribution (stdout/stderr)
- Node Distribution

#### 2. Kubernetes Infrastructure Monitoring
Detailed Kubernetes cluster infrastructure logs and metrics.

**Panels included:**
- KPI row: Total Requests, Pods, Containers, Namespaces
- Request Rate Timeline
- Top Pods by Log Volume (horizontal bar)
- Namespace, Container, and Node Distribution charts

#### 3. GPU & AI Workload Monitoring
GPU operator and AI workload monitoring.

**Panels included:**
- KPI metrics: GPU Logs, vLLM Logs, Observability Stack Logs
- Request Rate Timeline
- Stream Distribution
- Error Stream Timeline (stderr logs over time)

#### 4. LLM Inference Analytics
Detailed analytics for LLM inference workloads.

**Panels included:**
- KPI metrics: Total Requests, vLLM Logs, Pods, Containers
- Request Rate Over Time
- Top Pods by Log Volume
- Error Stream Timeline
- Recent Logs Table (detailed breakdown)

### Pre-built Visualizations

| ID | Title | Type | Description |
|----|-------|------|-------------|
| nav-panel | Dashboard Navigation | Markdown | Navigation panel with quick links |
| kpi-total-requests | Total Requests | Metric | Total request count |
| kpi-unique-pods | Active Pods | Metric | Unique pod count |
| kpi-containers | Active Containers | Metric | Unique container count |
| kpi-namespaces | Active Namespaces | Metric | Unique namespace count |
| kpi-gpu-logs | GPU Namespace Logs | Metric | GPU operator logs |
| kpi-vllm-logs | vLLM Inference Logs | Metric | vLLM namespace logs |
| kpi-obs-logs | Observability Stack Logs | Metric | Observability namespace logs |
| viz-request-timeline | Request Rate Over Time | Area Chart | Request rate by namespace |
| viz-namespace-pie | Namespace Distribution | Donut Chart | Log distribution by namespace |
| viz-pod-activity | Top Pods by Log Volume | Horizontal Bar | Top 15 pods by log count |
| viz-stream-dist | Log Stream Distribution | Pie Chart | stdout vs stderr |
| viz-container-dist | Container Log Distribution | Donut Chart | Logs by container |
| viz-node-dist | Node Log Distribution | Donut Chart | Logs by node |
| viz-error-timeline | Error Stream Timeline | Line Chart | stderr logs over time |
| viz-log-table | Recent Logs | Table | Detailed log breakdown |

### 3. Creating Custom Visualizations

#### Example: Request Latency Histogram
1. Go to **Visualize** > **Create visualization**
2. Select **Lens** or **TSVB**
3. Data source: `llm-logs-*`
4. X-axis: `@timestamp`
5. Y-axis: Average of `latency_ms`
6. Split by: `model.keyword`

#### Example: Token Usage Pie Chart
1. Go to **Visualize** > **Create visualization**
2. Select **Pie chart**
3. Metrics: Sum of `tokens_used`
4. Buckets: Terms on `model.keyword`

### 4. Discover - Log Exploration

1. Go to **Discover**
2. Select index pattern: `llm-logs-*`
3. **Useful queries:**

```
# Find slow requests (>5 seconds)
latency_ms > 5000

# Find errors
status_code >= 400

# Search by model
model: "mistral*"

# Find high token usage
tokens_used > 500
```

### 5. Alerting (Kibana Alerting)

#### Create Alert for High Latency
1. Go to **Stack Management** > **Rules and Connectors**
2. Click **Create rule**
3. Rule type: **Elasticsearch query**
4. Index: `llm-logs-*`
5. Query: `latency_ms > 10000`
6. Threshold: > 5 documents in 5 minutes
7. Action: Send to Slack/Email

---

## Logstash Pipelines

### Pipeline Configuration

The stack includes 3 specialized pipelines:

#### 1. LLM Pipeline (llm-pipeline.conf)
Processes inference server logs:
- Extracts request_id, model, latency, tokens
- Calculates latency buckets (fast/medium/slow)
- Detects potential hallucinations
- Adds quality metrics

**Index:** `llm-logs-YYYY.MM.dd`

#### 2. GPU Pipeline (gpu-pipeline.conf)
Processes DCGM and GPU events:
- Parses XID errors
- Tracks thermal events
- Monitors ECC errors
- Power violation detection

**Index:** `gpu-events-YYYY.MM.dd`

#### 3. K8s Pipeline (k8s-pipeline.conf)
Processes Kubernetes events:
- OOM kills
- Scheduling failures
- Node issues
- Pod lifecycle events

**Index:** `k8s-events-YYYY.MM.dd`

---

## Elasticsearch Queries

### Check Cluster Health
```bash
curl -X GET "http://elasticsearch.llm-observability.svc:9200/_cluster/health?pretty"
```

### List Indices
```bash
curl -X GET "http://elasticsearch.llm-observability.svc:9200/_cat/indices?v"
```

### Search Recent LLM Logs
```bash
curl -X GET "http://elasticsearch.llm-observability.svc:9200/llm-logs-*/_search?pretty" \
  -H "Content-Type: application/json" -d'
{
  "query": {"match_all": {}},
  "size": 10,
  "sort": [{"@timestamp": "desc"}]
}'
```

### Aggregate Latency Stats
```bash
curl -X GET "http://elasticsearch.llm-observability.svc:9200/llm-logs-*/_search?pretty" \
  -H "Content-Type: application/json" -d'
{
  "size": 0,
  "aggs": {
    "latency_stats": {
      "stats": {"field": "latency_ms"}
    },
    "latency_percentiles": {
      "percentiles": {"field": "latency_ms", "percents": [50, 90, 95, 99]}
    }
  }
}'
```

---

## Grafana Integration

### Elasticsearch Data Source
1. Go to **Configuration** > **Data Sources**
2. Add **Elasticsearch**
3. URL: `http://elasticsearch.llm-observability.svc:9200`
4. Index name: `llm-logs-*`
5. Time field: `@timestamp`

---

## Filebeat Log Sources

Filebeat collects logs from:
- `/var/log/containers/*vllm*.log` - vLLM inference logs
- `/var/log/containers/*nim*.log` - NIM inference logs
- `/var/log/containers/*tgi*.log` - TGI inference logs
- `/var/log/containers/*gpu*.log` - GPU-related logs
- Kubernetes API events

---

## Troubleshooting

### Kibana shows "No data"
1. Check Filebeat pods: `kubectl get pods -n llm-observability -l app=filebeat`
2. Check Logstash: `kubectl logs deployment/logstash -n llm-observability`
3. Verify indices: `curl elasticsearch:9200/_cat/indices`

### Elasticsearch yellow status
- Single-node cluster cannot replicate
- Normal for development environments
- For production, add more ES nodes

### Missing GPU events
- Ensure DCGM exporter is running in gpu-operator namespace
- Check Prometheus scraping DCGM metrics

---

## Quick Commands

```bash
# Check Elasticsearch health
kubectl exec -n llm-observability elasticsearch-0 -- curl -s localhost:9200/_cluster/health

# Check Logstash pipeline stats
kubectl exec -n llm-observability deployment/logstash -- curl -s localhost:9600/_node/stats/pipelines

# View Filebeat logs
kubectl logs -n llm-observability -l app=filebeat --tail=50

# Port-forward Kibana locally
kubectl port-forward svc/kibana 5601:5601 -n llm-observability
```
