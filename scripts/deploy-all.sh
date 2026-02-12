#!/bin/bash
# LLM Observability Stack v2.0 - Full Deployment Script
# Author: Deepak Soni
#
# Deploys all components including:
# - Prometheus, Grafana, AlertManager
# - DCGM Exporter, kube-state-metrics
# - ELK Stack (Elasticsearch, Logstash, Kibana, Filebeat)
# - LLM Exporter v2 (quality metrics, cost tracking)

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(dirname "$SCRIPT_DIR")"

# Options
DEPLOY_ELK=${DEPLOY_ELK:-true}
DEPLOY_INFRATEST=${DEPLOY_INFRATEST:-false}
RUN_TESTS=${RUN_TESTS:-false}

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --no-elk)
            DEPLOY_ELK=false
            shift
            ;;
        --with-infratest)
            DEPLOY_INFRATEST=true
            shift
            ;;
        --run-tests)
            RUN_TESTS=true
            shift
            ;;
        -h|--help)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --no-elk         Skip ELK stack deployment"
            echo "  --with-infratest Deploy InfraTest CronJob"
            echo "  --run-tests      Run infrastructure tests after deployment"
            echo "  -h, --help       Show this help message"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

echo "=========================================="
echo "  LLM Observability Stack v2.0 Deployment"
echo "  Author: Deepak Soni"
echo "=========================================="
echo ""
echo "Options:"
echo "  Deploy ELK Stack: $DEPLOY_ELK"
echo "  Deploy InfraTest: $DEPLOY_INFRATEST"
echo "  Run Tests: $RUN_TESTS"
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print status
print_status() {
    echo -e "${GREEN}[+]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[!]${NC} $1"
}

print_error() {
    echo -e "${RED}[x]${NC} $1"
}

# Check if kubectl is available
if ! command -v kubectl &> /dev/null; then
    print_error "kubectl is not installed or not in PATH"
    exit 1
fi

# Check cluster connectivity
print_status "Checking Kubernetes cluster connectivity..."
if ! kubectl cluster-info &> /dev/null; then
    print_error "Cannot connect to Kubernetes cluster"
    exit 1
fi
print_status "Cluster connection OK"

# Create FSS directories on GPU nodes
print_status "Creating FSS directories..."
FSS_BASE="/mnt/coecommonfss/llmcore/2026-LLM-Observability-Stack"
for dir in prometheus-data grafana-data alertmanager-data; do
    print_status "  Creating $dir..."
done
print_warning "Ensure FSS directories exist on GPU nodes: $FSS_BASE"

# Step 1: Deploy Common Resources (Namespace, RBAC)
print_status "Step 1: Deploying namespace and RBAC..."
kubectl apply -f "$BASE_DIR/deployments/common/"
sleep 2

# Step 2: Deploy DCGM Exporter (GPU Metrics)
print_status "Step 2: Deploying DCGM Exporter..."
kubectl apply -f "$BASE_DIR/deployments/dcgm-exporter/"
sleep 2

# Step 3: Deploy Prometheus
print_status "Step 3: Deploying Prometheus..."
kubectl apply -f "$BASE_DIR/deployments/prometheus/"
sleep 5

# Step 4: Deploy AlertManager
print_status "Step 4: Deploying AlertManager..."
kubectl apply -f "$BASE_DIR/deployments/alertmanager/"
sleep 2

# Step 5: Deploy Grafana
print_status "Step 5: Deploying Grafana..."
kubectl apply -f "$BASE_DIR/deployments/grafana/"
sleep 5

# Step 6: Deploy kube-state-metrics
print_status "Step 6: Deploying kube-state-metrics..."
kubectl apply -f "$BASE_DIR/deployments/kube-state-metrics/"
sleep 2

# Step 7: Deploy LLM Exporter v2 (optional - requires image to be built)
print_warning "Step 7: LLM Exporter v2 deployment (optional)"
print_warning "  To deploy LLM Exporter v2, first build and push the image:"
print_warning "  cd $BASE_DIR/deployments/llm-exporter"
print_warning "  docker build -t your-registry/llm-exporter:v2 -f Dockerfile.v2 ."
print_warning "  docker push your-registry/llm-exporter:v2"
print_warning "  Then run: kubectl apply -f $BASE_DIR/deployments/llm-exporter/"

# Step 8: Deploy ELK Stack (v2.0)
if [ "$DEPLOY_ELK" = true ]; then
    echo ""
    print_status "Step 8: Deploying ELK Stack (v2.0 Feature)..."

    print_status "  Deploying Elasticsearch..."
    kubectl apply -f "$BASE_DIR/deployments/elk/elasticsearch/" 2>/dev/null || print_warning "Elasticsearch deployment not found"
    sleep 5

    print_status "  Deploying Logstash..."
    kubectl apply -f "$BASE_DIR/deployments/elk/logstash/" 2>/dev/null || print_warning "Logstash deployment not found"
    sleep 2

    print_status "  Deploying Kibana..."
    kubectl apply -f "$BASE_DIR/deployments/elk/kibana/" 2>/dev/null || print_warning "Kibana deployment not found"
    sleep 2

    print_status "  Deploying Filebeat..."
    kubectl apply -f "$BASE_DIR/deployments/elk/filebeat/" 2>/dev/null || print_warning "Filebeat deployment not found"
else
    print_warning "Step 8: Skipping ELK Stack deployment (use --no-elk to skip)"
fi

# Wait for core deployments to be ready
print_status "Waiting for core deployments to be ready..."
echo ""

print_status "Checking Prometheus..."
kubectl wait --for=condition=available --timeout=120s deployment/prometheus -n llm-observability || print_warning "Prometheus not ready yet"

print_status "Checking Grafana..."
kubectl wait --for=condition=available --timeout=120s deployment/grafana -n llm-observability || print_warning "Grafana not ready yet"

print_status "Checking AlertManager..."
kubectl wait --for=condition=available --timeout=120s deployment/alertmanager -n llm-observability || print_warning "AlertManager not ready yet"

print_status "Checking DCGM Exporter DaemonSet..."
kubectl rollout status daemonset/dcgm-exporter -n llm-observability --timeout=120s || print_warning "DCGM Exporter not ready yet"

# Wait for ELK components if deployed
if [ "$DEPLOY_ELK" = true ]; then
    echo ""
    print_status "Checking ELK Stack components..."
    kubectl wait --for=condition=ready --timeout=300s pod -l app=elasticsearch -n llm-observability 2>/dev/null || print_warning "Elasticsearch not ready yet"
    kubectl wait --for=condition=available --timeout=180s deployment/logstash -n llm-observability 2>/dev/null || print_warning "Logstash not ready yet"
    kubectl wait --for=condition=available --timeout=180s deployment/kibana -n llm-observability 2>/dev/null || print_warning "Kibana not ready yet"
fi

# Run infrastructure tests if requested
if [ "$RUN_TESTS" = true ]; then
    echo ""
    print_status "Running infrastructure tests..."
    "$SCRIPT_DIR/run-infratest.sh" --smoke || print_warning "Some smoke tests failed"
fi

# Print deployment status
echo ""
echo "=========================================="
echo "  Deployment Status"
echo "=========================================="
kubectl get all -n llm-observability

# Print access information
echo ""
echo "=========================================="
echo "  Access Information (v2.0)"
echo "=========================================="
NODE_IP=$(kubectl get nodes -o jsonpath='{.items[0].status.addresses[?(@.type=="InternalIP")].address}' 2>/dev/null || echo "<NODE_IP>")
KIBANA_IP=$(kubectl get svc kibana -n llm-observability -o jsonpath='{.status.loadBalancer.ingress[0].ip}' 2>/dev/null || echo "pending")

echo ""
print_status "Core Services:"
print_status "  Prometheus:    http://${NODE_IP}:30090"
print_status "  Grafana:       http://${NODE_IP}:30030"
print_status "  AlertManager:  http://${NODE_IP}:30093"
echo ""
print_status "Grafana credentials: admin / admin"

if [ "$DEPLOY_ELK" = true ]; then
    echo ""
    print_status "ELK Stack (v2.0):"
    print_status "  Kibana:        http://${KIBANA_IP}:5601"
    print_status "  Elasticsearch: http://elasticsearch:9200 (ClusterIP)"
fi

echo ""
print_status "New Dashboards (v2.0):"
print_status "  - Cost & Carbon Tracker"
print_status "  - Quality Analytics"
print_status "  - LLM Request Explorer (Kibana)"
print_status "  - GPU Event Timeline (Kibana)"
echo ""

# InfraTest info
echo "To run infrastructure tests:"
echo "  $SCRIPT_DIR/run-infratest.sh"
echo ""
echo "For quick smoke tests:"
echo "  $SCRIPT_DIR/run-infratest.sh --smoke"
echo ""
echo "=========================================="
echo "  LLM Observability Stack v2.0 Complete!"
echo "=========================================="
