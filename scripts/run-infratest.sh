#!/bin/bash
#
# Run Infrastructure Tests for LLM Observability Stack v2.0
#

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
INFRATEST_DIR="$PROJECT_DIR/infratest"

echo "=============================================="
echo "  LLM Infrastructure Test Suite v2.0         "
echo "=============================================="
echo ""
echo "Timestamp: $(date)"
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Default settings
MARKERS=""
VERBOSE="-v"
HTML_REPORT=true
JSON_REPORT=true

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --smoke)
            MARKERS="-m smoke"
            shift
            ;;
        --critical)
            MARKERS="-m critical"
            shift
            ;;
        --gpu)
            MARKERS="-m gpu"
            shift
            ;;
        --k8s)
            MARKERS="-m k8s"
            shift
            ;;
        --llm)
            MARKERS="-m llm"
            shift
            ;;
        --performance)
            MARKERS="-m performance"
            shift
            ;;
        --elk)
            MARKERS="-m elk"
            shift
            ;;
        --no-html)
            HTML_REPORT=false
            shift
            ;;
        --no-json)
            JSON_REPORT=false
            shift
            ;;
        --quiet)
            VERBOSE=""
            shift
            ;;
        -h|--help)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --smoke        Run only smoke tests (quick health checks)"
            echo "  --critical     Run only critical tests"
            echo "  --gpu          Run only GPU-related tests"
            echo "  --k8s          Run only Kubernetes tests"
            echo "  --llm          Run only LLM endpoint tests"
            echo "  --performance  Run only performance tests"
            echo "  --elk          Run only ELK stack tests"
            echo "  --no-html      Disable HTML report generation"
            echo "  --no-json      Disable JSON report generation"
            echo "  --quiet        Reduce output verbosity"
            echo "  -h, --help     Show this help message"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

# Check Python and pip
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}[ERROR]${NC} Python 3 is not installed"
    exit 1
fi

# Set environment variables
export KUBECONFIG=${KUBECONFIG:-~/.kube/config}
export PROMETHEUS_URL=${PROMETHEUS_URL:-http://prometheus.llm-observability.svc:9090}
export GRAFANA_URL=${GRAFANA_URL:-http://grafana.llm-observability.svc:3000}
export ELASTICSEARCH_URL=${ELASTICSEARCH_URL:-http://elasticsearch.llm-observability.svc:9200}
export KIBANA_URL=${KIBANA_URL:-http://kibana.llm-observability.svc:5601}
export LLM_ENDPOINTS=${LLM_ENDPOINTS:-http://vllm.nim-bench.svc:8000}

echo "Environment:"
echo "  PROMETHEUS_URL: $PROMETHEUS_URL"
echo "  ELASTICSEARCH_URL: $ELASTICSEARCH_URL"
echo "  LLM_ENDPOINTS: $LLM_ENDPOINTS"
echo ""

# Ensure reports directory exists
mkdir -p "$INFRATEST_DIR/reports"

# Generate timestamp for report files
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

# Build pytest command
CMD="python3 -m pytest $INFRATEST_DIR/tests"
CMD="$CMD $VERBOSE"
CMD="$CMD $MARKERS"

if [ "$HTML_REPORT" = true ]; then
    CMD="$CMD --html=$INFRATEST_DIR/reports/infratest_$TIMESTAMP.html --self-contained-html"
fi

if [ "$JSON_REPORT" = true ]; then
    CMD="$CMD --json-report --json-report-file=$INFRATEST_DIR/reports/results_$TIMESTAMP.json"
fi

echo -e "${CYAN}Running tests...${NC}"
echo "Command: $CMD"
echo ""

# Run tests
cd "$INFRATEST_DIR"
$CMD
EXIT_CODE=$?

# Print summary
echo ""
echo "=============================================="
echo "  Test Run Complete                          "
echo "=============================================="
echo ""

if [ "$JSON_REPORT" = true ] && [ -f "$INFRATEST_DIR/reports/results_$TIMESTAMP.json" ]; then
    echo -e "${CYAN}Test Summary:${NC}"
    python3 -c "
import json
with open('$INFRATEST_DIR/reports/results_$TIMESTAMP.json') as f:
    data = json.load(f)
    summary = data.get('summary', {})
    print(f'  Total:   {summary.get(\"total\", 0)}')
    print(f'  Passed:  \033[92m{summary.get(\"passed\", 0)}\033[0m')
    print(f'  Failed:  \033[91m{summary.get(\"failed\", 0)}\033[0m')
    print(f'  Skipped: \033[93m{summary.get(\"skipped\", 0)}\033[0m')
    total = summary.get('total', 0)
    passed = summary.get('passed', 0)
    if total > 0:
        print(f'  Pass Rate: {(passed/total)*100:.1f}%')
"
fi

echo ""
echo "Reports saved to: $INFRATEST_DIR/reports/"

if [ "$HTML_REPORT" = true ]; then
    echo "  HTML: infratest_$TIMESTAMP.html"
fi
if [ "$JSON_REPORT" = true ]; then
    echo "  JSON: results_$TIMESTAMP.json"
fi

exit $EXIT_CODE
