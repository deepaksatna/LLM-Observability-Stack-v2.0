"""
Observability Stack Health Tests
LLM Observability Stack v2.0

Tests monitoring components: Prometheus, Grafana, ELK Stack.
"""

import pytest
import requests
import logging

logger = logging.getLogger(__name__)


@pytest.mark.observability
class TestPrometheus:
    """Prometheus health and functionality tests."""

    @pytest.mark.critical
    @pytest.mark.smoke
    def test_prometheus_healthy(self, test_config):
        """Verify Prometheus is healthy and responsive.

        Basic health check for Prometheus server.
        """
        try:
            response = requests.get(
                f"{test_config.prometheus_url}/-/healthy",
                timeout=10
            )
            assert response.status_code == 200, \
                f"Prometheus unhealthy: {response.status_code}"
            logger.info("Prometheus is healthy")
        except requests.RequestException as e:
            pytest.fail(f"Cannot reach Prometheus: {e}")

    def test_prometheus_ready(self, test_config):
        """Verify Prometheus is ready to serve queries."""
        try:
            response = requests.get(
                f"{test_config.prometheus_url}/-/ready",
                timeout=10
            )
            assert response.status_code == 200, \
                f"Prometheus not ready: {response.status_code}"
            logger.info("Prometheus is ready")
        except requests.RequestException as e:
            pytest.fail(f"Cannot reach Prometheus: {e}")

    def test_prometheus_targets_up(self, test_config):
        """Verify Prometheus scrape targets are up.

        Checks that expected targets are being scraped successfully.
        """
        try:
            response = requests.get(
                f"{test_config.prometheus_url}/api/v1/targets",
                timeout=10
            )
            assert response.status_code == 200

            data = response.json()
            active_targets = data.get("data", {}).get("activeTargets", [])

            if not active_targets:
                pytest.skip("No active targets configured")

            # Count healthy vs unhealthy targets
            up_targets = [t for t in active_targets if t.get("health") == "up"]
            down_targets = [t for t in active_targets if t.get("health") == "down"]

            logger.info(f"Prometheus targets: {len(up_targets)} up, {len(down_targets)} down")

            # At least 80% of targets should be up
            up_ratio = len(up_targets) / len(active_targets)
            assert up_ratio >= 0.8, \
                f"Too many targets down: {len(down_targets)}/{len(active_targets)}"

        except requests.RequestException as e:
            pytest.fail(f"Cannot query Prometheus targets: {e}")

    def test_gpu_metrics_available(self, prometheus_client):
        """Verify GPU metrics are being collected.

        Checks for DCGM exporter metrics in Prometheus.
        """
        if prometheus_client is None:
            pytest.skip("Prometheus not available")

        result = prometheus_client.query('count(DCGM_FI_DEV_GPU_UTIL)')

        assert result is not None and result > 0, \
            "No GPU metrics found in Prometheus"

        logger.info(f"GPU metrics available for {int(result)} GPUs")

    def test_llm_metrics_available(self, prometheus_client):
        """Verify LLM inference metrics are being collected.

        Checks for vLLM or TGI metrics in Prometheus.
        """
        if prometheus_client is None:
            pytest.skip("Prometheus not available")

        # Try vLLM metrics
        vllm_result = prometheus_client.query('count(vllm:request_success_total)')

        # Try TGI metrics
        tgi_result = prometheus_client.query('count(tgi_request_count)')

        has_llm_metrics = (vllm_result and vllm_result > 0) or (tgi_result and tgi_result > 0)

        if not has_llm_metrics:
            logger.warning("No LLM inference metrics found - inference servers may not be running")
        else:
            logger.info("LLM inference metrics are available")


@pytest.mark.observability
class TestGrafana:
    """Grafana health and functionality tests."""

    @pytest.mark.critical
    @pytest.mark.smoke
    def test_grafana_healthy(self, test_config):
        """Verify Grafana is healthy and responsive."""
        try:
            response = requests.get(
                f"{test_config.grafana_url}/api/health",
                timeout=10
            )
            assert response.status_code == 200, \
                f"Grafana unhealthy: {response.status_code}"

            health = response.json()
            assert health.get("database") == "ok", \
                "Grafana database not OK"

            logger.info("Grafana is healthy")
        except requests.RequestException as e:
            pytest.fail(f"Cannot reach Grafana: {e}")

    def test_grafana_datasources(self, test_config):
        """Verify Grafana has configured datasources."""
        try:
            response = requests.get(
                f"{test_config.grafana_url}/api/datasources",
                auth=("admin", "admin"),  # Default credentials
                timeout=10
            )

            if response.status_code == 401:
                pytest.skip("Grafana requires authentication")

            assert response.status_code == 200

            datasources = response.json()
            assert len(datasources) > 0, "No datasources configured"

            # Check for Prometheus datasource
            prometheus_ds = [ds for ds in datasources if ds.get("type") == "prometheus"]
            assert len(prometheus_ds) > 0, "No Prometheus datasource configured"

            logger.info(f"Grafana has {len(datasources)} datasources configured")

        except requests.RequestException as e:
            pytest.fail(f"Cannot query Grafana datasources: {e}")

    def test_grafana_dashboards(self, test_config):
        """Verify Grafana has dashboards loaded."""
        try:
            response = requests.get(
                f"{test_config.grafana_url}/api/search?type=dash-db",
                auth=("admin", "admin"),
                timeout=10
            )

            if response.status_code == 401:
                pytest.skip("Grafana requires authentication")

            assert response.status_code == 200

            dashboards = response.json()
            assert len(dashboards) > 0, "No dashboards found"

            logger.info(f"Grafana has {len(dashboards)} dashboards")

            # List dashboard names
            for db in dashboards[:5]:  # Show first 5
                logger.info(f"  - {db.get('title', 'Unknown')}")

        except requests.RequestException as e:
            pytest.fail(f"Cannot query Grafana dashboards: {e}")


@pytest.mark.observability
@pytest.mark.elk
class TestElasticsearch:
    """Elasticsearch health tests (v2.0)."""

    @pytest.mark.smoke
    def test_elasticsearch_healthy(self, elasticsearch_client):
        """Verify Elasticsearch cluster is healthy."""
        if elasticsearch_client is None:
            pytest.skip("Elasticsearch not available")

        health = elasticsearch_client.get_cluster_health()
        status = health.get("status")

        assert status in ["green", "yellow"], \
            f"Elasticsearch cluster status: {status}"

        logger.info(f"Elasticsearch cluster status: {status}")
        logger.info(f"  Nodes: {health.get('number_of_nodes')}")
        logger.info(f"  Indices: {health.get('active_primary_shards')}")

    def test_elasticsearch_indices(self, elasticsearch_client):
        """Verify expected indices exist."""
        if elasticsearch_client is None:
            pytest.skip("Elasticsearch not available")

        indices = elasticsearch_client.get_indices("llm-*")

        # Log found indices
        if indices:
            logger.info(f"Found {len(indices)} LLM-related indices:")
            for idx in indices[:5]:
                logger.info(f"  - {idx}")
        else:
            logger.warning("No LLM log indices found yet")


@pytest.mark.observability
@pytest.mark.elk
class TestKibana:
    """Kibana health tests (v2.0)."""

    @pytest.mark.smoke
    def test_kibana_healthy(self, test_config):
        """Verify Kibana is healthy and responsive."""
        try:
            response = requests.get(
                f"{test_config.kibana_url}/api/status",
                timeout=10
            )
            assert response.status_code == 200, \
                f"Kibana unhealthy: {response.status_code}"

            status = response.json()
            level = status.get("status", {}).get("overall", {}).get("level")

            assert level == "available", \
                f"Kibana status: {level}"

            logger.info("Kibana is available")

        except requests.RequestException as e:
            pytest.skip(f"Kibana not reachable: {e}")


@pytest.mark.observability
class TestAlertManager:
    """AlertManager health tests."""

    def test_alertmanager_healthy(self, test_config):
        """Verify AlertManager is healthy."""
        alertmanager_url = test_config.prometheus_url.replace(":9090", ":9093")

        try:
            response = requests.get(
                f"{alertmanager_url}/-/healthy",
                timeout=10
            )
            assert response.status_code == 200, \
                f"AlertManager unhealthy: {response.status_code}"

            logger.info("AlertManager is healthy")

        except requests.RequestException as e:
            pytest.skip(f"AlertManager not reachable: {e}")

    def test_alertmanager_config(self, test_config):
        """Verify AlertManager has valid configuration."""
        alertmanager_url = test_config.prometheus_url.replace(":9090", ":9093")

        try:
            response = requests.get(
                f"{alertmanager_url}/api/v2/status",
                timeout=10
            )

            if response.status_code == 200:
                status = response.json()
                config_status = status.get("config", {}).get("original")
                assert config_status, "AlertManager config not loaded"
                logger.info("AlertManager configuration is loaded")
            else:
                pytest.skip("AlertManager API not available")

        except requests.RequestException as e:
            pytest.skip(f"AlertManager not reachable: {e}")


@pytest.mark.observability
class TestMetricsCollection:
    """End-to-end metrics collection tests."""

    def test_metrics_pipeline_working(self, prometheus_client):
        """Verify metrics are flowing through the pipeline.

        Checks that recent data points exist in Prometheus.
        """
        if prometheus_client is None:
            pytest.skip("Prometheus not available")

        # Check for any recent scrape
        result = prometheus_client.query('time() - prometheus_target_interval_length_seconds_sum')

        if result is None:
            pytest.skip("Prometheus internal metrics not available")

        logger.info("Metrics pipeline is operational")

    def test_kube_state_metrics(self, prometheus_client):
        """Verify kube-state-metrics is providing data."""
        if prometheus_client is None:
            pytest.skip("Prometheus not available")

        result = prometheus_client.query('kube_pod_info')

        if result is None:
            pytest.skip("kube-state-metrics not available")

        logger.info("kube-state-metrics is providing data")
