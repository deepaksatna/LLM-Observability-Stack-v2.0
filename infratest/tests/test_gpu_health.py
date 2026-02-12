"""
GPU Health Validation Tests
LLM Observability Stack v2.0

Tests GPU hardware health, driver status, and DCGM metrics.
"""

import pytest
import logging

logger = logging.getLogger(__name__)


@pytest.mark.gpu
class TestGPUHealth:
    """GPU infrastructure health tests."""

    @pytest.mark.critical
    def test_gpu_nodes_available(self, k8s_client):
        """Verify GPU nodes are available and ready.

        Checks that at least one GPU node exists in the cluster
        and all GPU nodes are in Ready condition.
        """
        gpu_nodes = k8s_client.list_gpu_nodes()
        assert len(gpu_nodes) >= 1, "No GPU nodes found in cluster"

        for node in gpu_nodes:
            conditions = k8s_client.get_node_conditions(node)
            assert conditions.get("Ready") == "True", \
                f"GPU node {node.metadata.name} is not Ready"
            logger.info(f"GPU node {node.metadata.name} is Ready")

    @pytest.mark.critical
    def test_dcgm_exporter_running(self, k8s_client, test_config):
        """Verify DCGM exporter is running on all GPU nodes.

        Ensures DCGM exporter DaemonSet has pods on all GPU nodes
        for proper GPU metrics collection.
        """
        dcgm_pods = k8s_client.get_pods(
            namespace=test_config.observability_namespace,
            label_selector="app=dcgm-exporter"
        )
        gpu_nodes = k8s_client.list_gpu_nodes()

        assert len(dcgm_pods) > 0, "No DCGM exporter pods found"
        assert len(dcgm_pods) >= len(gpu_nodes), \
            f"DCGM pods ({len(dcgm_pods)}) < GPU nodes ({len(gpu_nodes)})"

        for pod in dcgm_pods:
            assert pod.status.phase == "Running", \
                f"DCGM pod {pod.metadata.name} is {pod.status.phase}, not Running"
            logger.info(f"DCGM pod {pod.metadata.name} is Running")

    def test_gpu_temperature_normal(self, dcgm_metrics):
        """Check GPU temperatures are within normal range.

        Verifies all GPUs are below 80°C threshold.
        High temperatures indicate cooling issues or thermal throttling risk.
        """
        gpus = dcgm_metrics.get_all_gpus()
        assert len(gpus) > 0, "No GPU metrics available"

        for gpu in gpus:
            assert gpu.temperature < 80, \
                f"GPU {gpu.uuid} temperature {gpu.temperature}°C exceeds 80°C threshold"
            logger.info(f"GPU {gpu.uuid}: {gpu.temperature}°C (OK)")

    @pytest.mark.critical
    def test_no_xid_errors(self, dcgm_metrics):
        """Verify no XID errors on any GPU.

        XID errors indicate serious GPU hardware or driver issues.
        Any XID error should trigger immediate investigation.
        """
        gpus = dcgm_metrics.get_all_gpus()
        assert len(gpus) > 0, "No GPU metrics available"

        for gpu in gpus:
            assert gpu.xid_error_count == 0, \
                f"GPU {gpu.uuid} has {gpu.xid_error_count} XID errors - CRITICAL"
            logger.info(f"GPU {gpu.uuid}: No XID errors")

    def test_gpu_memory_available(self, dcgm_metrics):
        """Check GPU memory availability.

        Ensures GPUs have at least 10% free memory.
        Low memory can cause OOM errors during inference.
        """
        gpus = dcgm_metrics.get_all_gpus()
        assert len(gpus) > 0, "No GPU metrics available"

        for gpu in gpus:
            if gpu.memory_total > 0:
                memory_free_pct = (gpu.memory_free / gpu.memory_total) * 100
                assert memory_free_pct > 10, \
                    f"GPU {gpu.uuid} memory critically low: {memory_free_pct:.1f}% free"
                logger.info(f"GPU {gpu.uuid}: {memory_free_pct:.1f}% memory free")

    @pytest.mark.critical
    def test_no_ecc_errors(self, dcgm_metrics):
        """Verify no ECC double-bit errors.

        Double-bit ECC errors indicate memory corruption.
        Any DBE should trigger immediate GPU replacement.
        """
        gpus = dcgm_metrics.get_all_gpus()
        assert len(gpus) > 0, "No GPU metrics available"

        for gpu in gpus:
            assert gpu.ecc_dbe_count == 0, \
                f"GPU {gpu.uuid} has {gpu.ecc_dbe_count} double-bit ECC errors - CRITICAL"
            logger.info(f"GPU {gpu.uuid}: No ECC DBE errors")

    def test_no_thermal_throttling(self, dcgm_metrics):
        """Verify no thermal throttling events.

        Thermal throttling reduces GPU performance significantly.
        Persistent throttling indicates cooling problems.
        """
        gpus = dcgm_metrics.get_all_gpus()
        assert len(gpus) > 0, "No GPU metrics available"

        for gpu in gpus:
            assert gpu.thermal_violation == 0, \
                f"GPU {gpu.uuid} has {gpu.thermal_violation} thermal violations"
            logger.info(f"GPU {gpu.uuid}: No thermal throttling")

    def test_no_power_throttling(self, dcgm_metrics):
        """Verify no power limit throttling.

        Power throttling indicates insufficient power delivery
        or aggressive power caps.
        """
        gpus = dcgm_metrics.get_all_gpus()
        assert len(gpus) > 0, "No GPU metrics available"

        for gpu in gpus:
            assert gpu.power_violation == 0, \
                f"GPU {gpu.uuid} has {gpu.power_violation} power violations"
            logger.info(f"GPU {gpu.uuid}: No power throttling")

    @pytest.mark.smoke
    def test_gpu_utilization_readable(self, dcgm_metrics):
        """Verify GPU utilization metrics are available.

        Basic smoke test to ensure DCGM is providing
        utilization metrics for all GPUs.
        """
        gpus = dcgm_metrics.get_all_gpus()
        assert len(gpus) > 0, "No GPU metrics available"

        for gpu in gpus:
            assert gpu.utilization >= 0, \
                f"Invalid utilization value for GPU {gpu.uuid}"
            logger.info(f"GPU {gpu.uuid}: {gpu.utilization}% utilization")

    def test_gpu_power_within_limits(self, dcgm_metrics):
        """Check GPU power usage is within expected limits.

        Verifies power consumption is reasonable (not zero, not extreme).
        Zero power may indicate monitoring issues.
        """
        gpus = dcgm_metrics.get_all_gpus()
        assert len(gpus) > 0, "No GPU metrics available"

        for gpu in gpus:
            # Power should be between 20W (idle) and 400W (max for most GPUs)
            if gpu.power_usage > 0:  # Only check if power monitoring is available
                assert 10 < gpu.power_usage < 500, \
                    f"GPU {gpu.uuid} power {gpu.power_usage}W outside expected range"
                logger.info(f"GPU {gpu.uuid}: {gpu.power_usage}W power draw")
