"""
Pytest Configuration and Fixtures for LLM Infrastructure Testing
LLM Observability Stack v2.0
"""

import os
import json
import pytest
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

import requests
from kubernetes import client, config
from prometheus_api_client import PrometheusConnect

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================================
# Configuration
# ============================================================================

@dataclass
class TestConfig:
    """Test configuration settings."""
    prometheus_url: str = os.getenv("PROMETHEUS_URL", "http://prometheus:9090")
    grafana_url: str = os.getenv("GRAFANA_URL", "http://grafana:3000")
    elasticsearch_url: str = os.getenv("ELASTICSEARCH_URL", "http://elasticsearch:9200")
    kibana_url: str = os.getenv("KIBANA_URL", "http://kibana:5601")
    llm_endpoints: List[str] = None
    observability_namespace: str = os.getenv("OBSERVABILITY_NAMESPACE", "llm-observability")
    inference_namespace: str = os.getenv("INFERENCE_NAMESPACE", "nim-bench")
    kubeconfig_path: str = os.getenv("KUBECONFIG", None)

    def __post_init__(self):
        endpoints_str = os.getenv("LLM_ENDPOINTS", "http://vllm:8000")
        self.llm_endpoints = [e.strip() for e in endpoints_str.split(",")]


# ============================================================================
# Fixtures - Configuration
# ============================================================================

@pytest.fixture(scope="session")
def test_config() -> TestConfig:
    """Provide test configuration."""
    return TestConfig()


@pytest.fixture(scope="session")
def baseline_metrics() -> Dict:
    """Load baseline metrics for regression testing."""
    baseline_path = os.path.join(os.path.dirname(__file__), "fixtures", "baseline_metrics.json")
    if os.path.exists(baseline_path):
        with open(baseline_path) as f:
            return json.load(f)
    return {
        "latency_p99": 5.0,
        "throughput_tokens_per_sec": 100,
        "gpu_utilization_min": 30,
        "kv_cache_usage_max": 95
    }


# ============================================================================
# Fixtures - Kubernetes Client
# ============================================================================

@pytest.fixture(scope="session")
def k8s_config(test_config: TestConfig):
    """Initialize Kubernetes configuration."""
    try:
        if test_config.kubeconfig_path:
            config.load_kube_config(test_config.kubeconfig_path)
        else:
            # Try in-cluster config first, fall back to local kubeconfig
            try:
                config.load_incluster_config()
            except config.ConfigException:
                config.load_kube_config()
        return True
    except Exception as e:
        logger.warning(f"Failed to load Kubernetes config: {e}")
        return False


@pytest.fixture(scope="session")
def k8s_client(k8s_config) -> Optional['KubernetesClient']:
    """Provide Kubernetes client wrapper."""
    if not k8s_config:
        pytest.skip("Kubernetes configuration not available")
    return KubernetesClient()


class KubernetesClient:
    """Kubernetes client wrapper with helper methods."""

    def __init__(self):
        self.core_v1 = client.CoreV1Api()
        self.apps_v1 = client.AppsV1Api()

    def list_nodes(self) -> List:
        """List all cluster nodes."""
        return self.core_v1.list_node().items

    def list_gpu_nodes(self) -> List:
        """List nodes with GPU resources."""
        nodes = self.list_nodes()
        gpu_nodes = []
        for node in nodes:
            allocatable = node.status.allocatable or {}
            if "nvidia.com/gpu" in allocatable:
                gpu_nodes.append(node)
        return gpu_nodes

    def get_pods(self, namespace: str = None, label_selector: str = None) -> List:
        """Get pods with optional filtering."""
        if namespace:
            return self.core_v1.list_namespaced_pod(
                namespace=namespace,
                label_selector=label_selector
            ).items
        return self.core_v1.list_pod_for_all_namespaces(
            label_selector=label_selector
        ).items

    def list_pvcs(self, namespace: str = None) -> List:
        """List PersistentVolumeClaims."""
        if namespace:
            return self.core_v1.list_namespaced_persistent_volume_claim(namespace).items
        return self.core_v1.list_persistent_volume_claim_for_all_namespaces().items

    def get_endpoints(self, name: str, namespace: str) -> Optional[Any]:
        """Get service endpoints."""
        try:
            return self.core_v1.read_namespaced_endpoints(name, namespace)
        except client.ApiException:
            return None

    def get_node_conditions(self, node) -> Dict[str, str]:
        """Extract node conditions as a dictionary."""
        return {c.type: c.status for c in node.status.conditions}


# ============================================================================
# Fixtures - Prometheus Client
# ============================================================================

@pytest.fixture(scope="session")
def prometheus_client(test_config: TestConfig) -> Optional['PrometheusClient']:
    """Provide Prometheus client wrapper."""
    try:
        prom = PrometheusConnect(url=test_config.prometheus_url, disable_ssl=True)
        # Test connection
        prom.check_prometheus_connection()
        return PrometheusClient(prom)
    except Exception as e:
        logger.warning(f"Failed to connect to Prometheus: {e}")
        return None


class PrometheusClient:
    """Prometheus client wrapper with helper methods."""

    def __init__(self, prom: PrometheusConnect):
        self.prom = prom

    def query(self, query: str) -> Optional[float]:
        """Execute a PromQL query and return single value."""
        try:
            result = self.prom.custom_query(query)
            if result and len(result) > 0:
                return float(result[0]["value"][1])
            return None
        except Exception as e:
            logger.error(f"Prometheus query failed: {e}")
            return None

    def query_range(self, query: str, start_time, end_time, step: str = "1m") -> List:
        """Execute a range query."""
        try:
            return self.prom.custom_query_range(
                query=query,
                start_time=start_time,
                end_time=end_time,
                step=step
            )
        except Exception as e:
            logger.error(f"Prometheus range query failed: {e}")
            return []


# ============================================================================
# Fixtures - DCGM Metrics
# ============================================================================

@pytest.fixture(scope="function")
def dcgm_metrics(prometheus_client: PrometheusClient) -> Optional['DCGMMetrics']:
    """Provide DCGM GPU metrics interface."""
    if prometheus_client is None:
        pytest.skip("Prometheus not available")
    return DCGMMetrics(prometheus_client)


@dataclass
class GPUInfo:
    """GPU information and metrics."""
    uuid: str
    node: str
    gpu_index: int
    temperature: float
    utilization: float
    memory_used: float
    memory_total: float
    memory_free: float
    power_usage: float
    xid_error_count: int
    thermal_violation: int
    power_violation: int
    ecc_dbe_count: int


class DCGMMetrics:
    """DCGM GPU metrics wrapper."""

    def __init__(self, prom: PrometheusClient):
        self.prom = prom

    def get_all_gpus(self) -> List[GPUInfo]:
        """Get metrics for all GPUs in the cluster."""
        gpus = []

        # Get GPU UUIDs
        result = self.prom.prom.custom_query('DCGM_FI_DEV_GPU_TEMP')

        for item in result:
            uuid = item["metric"].get("UUID", item["metric"].get("gpu", "unknown"))
            node = item["metric"].get("Hostname", item["metric"].get("instance", "unknown"))
            gpu_index = int(item["metric"].get("gpu", "0"))

            gpu = GPUInfo(
                uuid=uuid,
                node=node,
                gpu_index=gpu_index,
                temperature=self._get_metric(f'DCGM_FI_DEV_GPU_TEMP{{UUID="{uuid}"}}'),
                utilization=self._get_metric(f'DCGM_FI_DEV_GPU_UTIL{{UUID="{uuid}"}}'),
                memory_used=self._get_metric(f'DCGM_FI_DEV_FB_USED{{UUID="{uuid}"}}'),
                memory_total=self._get_metric(f'DCGM_FI_DEV_FB_TOTAL{{UUID="{uuid}"}}'),
                memory_free=self._get_metric(f'DCGM_FI_DEV_FB_FREE{{UUID="{uuid}"}}'),
                power_usage=self._get_metric(f'DCGM_FI_DEV_POWER_USAGE{{UUID="{uuid}"}}'),
                xid_error_count=int(self._get_metric(f'DCGM_FI_DEV_XID_ERRORS{{UUID="{uuid}"}}') or 0),
                thermal_violation=int(self._get_metric(f'DCGM_FI_DEV_THERMAL_VIOLATION{{UUID="{uuid}"}}') or 0),
                power_violation=int(self._get_metric(f'DCGM_FI_DEV_POWER_VIOLATION{{UUID="{uuid}"}}') or 0),
                ecc_dbe_count=int(self._get_metric(f'DCGM_FI_DEV_ECC_DBE_AGG_TOTAL{{UUID="{uuid}"}}') or 0)
            )
            gpus.append(gpu)

        return gpus

    def _get_metric(self, query: str) -> float:
        """Get a single metric value."""
        return self.prom.query(query) or 0.0


# ============================================================================
# Fixtures - LLM Endpoints
# ============================================================================

@pytest.fixture(scope="session")
def llm_endpoints(test_config: TestConfig) -> List[str]:
    """Provide list of LLM inference endpoints."""
    return test_config.llm_endpoints


# ============================================================================
# Fixtures - Elasticsearch Client
# ============================================================================

@pytest.fixture(scope="session")
def elasticsearch_client(test_config: TestConfig) -> Optional['ElasticsearchClient']:
    """Provide Elasticsearch client."""
    try:
        es = ElasticsearchClient(test_config.elasticsearch_url)
        if es.is_healthy():
            return es
        return None
    except Exception as e:
        logger.warning(f"Failed to connect to Elasticsearch: {e}")
        return None


class ElasticsearchClient:
    """Elasticsearch client wrapper."""

    def __init__(self, url: str):
        self.url = url.rstrip("/")

    def is_healthy(self) -> bool:
        """Check if Elasticsearch is healthy."""
        try:
            response = requests.get(f"{self.url}/_cluster/health", timeout=10)
            if response.ok:
                health = response.json()
                return health.get("status") in ["green", "yellow"]
            return False
        except Exception:
            return False

    def get_cluster_health(self) -> Dict:
        """Get cluster health status."""
        response = requests.get(f"{self.url}/_cluster/health", timeout=10)
        return response.json()

    def get_indices(self, pattern: str = "*") -> List[str]:
        """Get list of indices matching pattern."""
        response = requests.get(f"{self.url}/_cat/indices/{pattern}?format=json", timeout=10)
        if response.ok:
            return [idx["index"] for idx in response.json()]
        return []


# ============================================================================
# Pytest Hooks
# ============================================================================

def pytest_configure(config):
    """Configure pytest with custom settings."""
    # Ensure reports directory exists
    reports_dir = os.path.join(os.path.dirname(__file__), "reports")
    os.makedirs(reports_dir, exist_ok=True)


def pytest_html_report_title(report):
    """Set custom HTML report title."""
    report.title = "LLM Infrastructure Test Report"


def pytest_html_results_summary(prefix, summary, postfix):
    """Add custom summary to HTML report."""
    prefix.extend([
        f"<p>Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>",
        "<p>LLM Observability Stack v2.0 - Infrastructure Validation</p>"
    ])


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Add extra information to test reports."""
    outcome = yield
    report = outcome.get_result()

    # Add test markers as extra info
    if hasattr(item, "iter_markers"):
        markers = [m.name for m in item.iter_markers()]
        report.markers = markers


# ============================================================================
# Test Result Collection
# ============================================================================

class TestResultCollector:
    """Collect and process test results."""

    def __init__(self):
        self.results = []
        self.start_time = datetime.now()

    def add_result(self, name: str, passed: bool, duration: float,
                   category: str, message: str = ""):
        """Add a test result."""
        self.results.append({
            "name": name,
            "passed": passed,
            "duration": round(duration, 3),
            "category": category,
            "message": message,
            "timestamp": datetime.now().isoformat()
        })

    def get_summary(self) -> Dict:
        """Get test results summary."""
        passed = sum(1 for r in self.results if r["passed"])
        failed = sum(1 for r in self.results if not r["passed"])

        return {
            "total": len(self.results),
            "passed": passed,
            "failed": failed,
            "pass_rate": round((passed / len(self.results)) * 100, 1) if self.results else 0,
            "duration": (datetime.now() - self.start_time).total_seconds(),
            "tests": self.results
        }


@pytest.fixture(scope="session")
def result_collector() -> TestResultCollector:
    """Provide test result collector."""
    return TestResultCollector()
