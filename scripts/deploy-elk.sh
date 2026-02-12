#!/bin/bash
#
# Deploy ELK Stack for LLM Observability v2.0
# Deploys Elasticsearch, Logstash, Kibana, and Filebeat
#

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
NAMESPACE="${NAMESPACE:-llm-observability}"

echo "=============================================="
echo "  LLM Observability Stack v2.0 - ELK Setup   "
echo "=============================================="
echo ""
echo "Namespace: $NAMESPACE"
echo "Project Directory: $PROJECT_DIR"
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check prerequisites
check_prerequisites() {
    print_status "Checking prerequisites..."

    if ! command -v kubectl &> /dev/null; then
        print_error "kubectl is not installed"
        exit 1
    fi

    if ! kubectl cluster-info &> /dev/null; then
        print_error "Cannot connect to Kubernetes cluster"
        exit 1
    fi

    print_status "Prerequisites check passed"
}

# Create namespace if it doesn't exist
ensure_namespace() {
    print_status "Ensuring namespace $NAMESPACE exists..."
    kubectl get namespace "$NAMESPACE" &> /dev/null || \
        kubectl create namespace "$NAMESPACE"
}

# Deploy Elasticsearch
deploy_elasticsearch() {
    print_status "Deploying Elasticsearch..."
    kubectl apply -f "$PROJECT_DIR/deployments/elk/elasticsearch/01-elasticsearch.yaml"

    print_status "Waiting for Elasticsearch to be ready..."
    kubectl rollout status statefulset/elasticsearch -n "$NAMESPACE" --timeout=300s || true

    # Wait for Elasticsearch to be healthy
    local max_attempts=30
    local attempt=0
    while [ $attempt -lt $max_attempts ]; do
        if kubectl exec -n "$NAMESPACE" elasticsearch-0 -- curl -s http://localhost:9200/_cluster/health 2>/dev/null | grep -q '"status":"green"\|"status":"yellow"'; then
            print_status "Elasticsearch is healthy"
            break
        fi
        attempt=$((attempt + 1))
        echo "  Waiting for Elasticsearch... ($attempt/$max_attempts)"
        sleep 10
    done
}

# Deploy Logstash
deploy_logstash() {
    print_status "Deploying Logstash..."
    kubectl apply -f "$PROJECT_DIR/deployments/elk/logstash/01-logstash.yaml"

    print_status "Waiting for Logstash to be ready..."
    kubectl rollout status deployment/logstash -n "$NAMESPACE" --timeout=180s || true
}

# Deploy Kibana
deploy_kibana() {
    print_status "Deploying Kibana..."
    kubectl apply -f "$PROJECT_DIR/deployments/elk/kibana/01-kibana.yaml"

    print_status "Waiting for Kibana to be ready..."
    kubectl rollout status deployment/kibana -n "$NAMESPACE" --timeout=180s || true
}

# Deploy Filebeat
deploy_filebeat() {
    print_status "Deploying Filebeat DaemonSet..."
    kubectl apply -f "$PROJECT_DIR/deployments/elk/filebeat/01-filebeat.yaml"

    print_status "Waiting for Filebeat to be ready..."
    kubectl rollout status daemonset/filebeat -n "$NAMESPACE" --timeout=120s || true
}

# Import Kibana dashboards
import_kibana_dashboards() {
    print_status "Importing Kibana dashboards..."

    # Wait for Kibana to be fully ready
    local kibana_ready=false
    local max_attempts=20
    local attempt=0

    while [ $attempt -lt $max_attempts ]; do
        KIBANA_POD=$(kubectl get pods -n "$NAMESPACE" -l app=kibana -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)
        if [ -n "$KIBANA_POD" ]; then
            if kubectl exec -n "$NAMESPACE" "$KIBANA_POD" -- curl -s http://localhost:5601/api/status 2>/dev/null | grep -q '"level":"available"'; then
                kibana_ready=true
                break
            fi
        fi
        attempt=$((attempt + 1))
        echo "  Waiting for Kibana API... ($attempt/$max_attempts)"
        sleep 10
    done

    if [ "$kibana_ready" = true ]; then
        # Import dashboards
        for dashboard in "$PROJECT_DIR"/kibana-dashboards/*.ndjson; do
            if [ -f "$dashboard" ]; then
                print_status "Importing $(basename "$dashboard")..."
                kubectl exec -n "$NAMESPACE" "$KIBANA_POD" -- curl -s -X POST \
                    "http://localhost:5601/api/saved_objects/_import?overwrite=true" \
                    -H "kbn-xsrf: true" \
                    --form file=@- < "$dashboard" || true
            fi
        done
    else
        print_warning "Kibana not ready, skipping dashboard import"
    fi
}

# Show access information
show_access_info() {
    echo ""
    echo "=============================================="
    echo "  ELK Stack Deployment Complete!             "
    echo "=============================================="
    echo ""

    # Get service IPs
    KIBANA_IP=$(kubectl get svc kibana -n "$NAMESPACE" -o jsonpath='{.status.loadBalancer.ingress[0].ip}' 2>/dev/null || echo "pending")
    ES_CLUSTER_IP=$(kubectl get svc elasticsearch -n "$NAMESPACE" -o jsonpath='{.spec.clusterIP}' 2>/dev/null || echo "pending")

    echo "Services deployed:"
    echo "  - Elasticsearch: http://$ES_CLUSTER_IP:9200 (ClusterIP)"
    echo "  - Kibana: http://$KIBANA_IP:5601 (LoadBalancer)"
    echo "  - Logstash: logstash:5044 (ClusterIP)"
    echo "  - Filebeat: DaemonSet on all nodes"
    echo ""
    echo "To port-forward Kibana locally:"
    echo "  kubectl port-forward svc/kibana 5601:5601 -n $NAMESPACE"
    echo ""
    echo "To check pod status:"
    echo "  kubectl get pods -n $NAMESPACE -l component=elk-stack"
    echo ""
}

# Main execution
main() {
    check_prerequisites
    ensure_namespace

    echo ""
    print_status "Deploying ELK Stack components..."

    deploy_elasticsearch
    deploy_logstash
    deploy_kibana
    deploy_filebeat
    import_kibana_dashboards

    show_access_info
}

# Run main function
main "$@"
