"""
Kubernetes Cluster Validation Tests
LLM Observability Stack v2.0

Tests Kubernetes cluster health, node conditions, and resource availability.
"""

import pytest
import logging

logger = logging.getLogger(__name__)


@pytest.mark.k8s
class TestKubernetesHealth:
    """Kubernetes cluster health tests."""

    @pytest.mark.critical
    def test_all_nodes_ready(self, k8s_client):
        """Verify all cluster nodes are Ready.

        All nodes must be in Ready condition for reliable workload scheduling.
        """
        nodes = k8s_client.list_nodes()
        assert len(nodes) > 0, "No nodes found in cluster"

        for node in nodes:
            conditions = k8s_client.get_node_conditions(node)
            assert conditions.get("Ready") == "True", \
                f"Node {node.metadata.name} is not Ready"
            logger.info(f"Node {node.metadata.name}: Ready")

    @pytest.mark.critical
    def test_no_node_pressure(self, k8s_client):
        """Verify no nodes have resource pressure conditions.

        Checks for DiskPressure, MemoryPressure, and PIDPressure.
        Any pressure condition indicates resource exhaustion.
        """
        nodes = k8s_client.list_nodes()

        for node in nodes:
            conditions = k8s_client.get_node_conditions(node)

            assert conditions.get("DiskPressure") == "False", \
                f"Node {node.metadata.name} has DiskPressure"
            assert conditions.get("MemoryPressure") == "False", \
                f"Node {node.metadata.name} has MemoryPressure"
            assert conditions.get("PIDPressure") == "False", \
                f"Node {node.metadata.name} has PIDPressure"

            logger.info(f"Node {node.metadata.name}: No resource pressure")

    def test_observability_pods_running(self, k8s_client, test_config):
        """Verify all observability stack pods are running.

        Checks core observability components: Prometheus, Grafana,
        DCGM Exporter, and kube-state-metrics.
        """
        required_apps = [
            "prometheus",
            "grafana",
            "dcgm-exporter",
            "kube-state-metrics",
        ]

        namespace = test_config.observability_namespace

        for app in required_apps:
            pods = k8s_client.get_pods(
                namespace=namespace,
                label_selector=f"app={app}"
            )
            assert len(pods) > 0, \
                f"No {app} pods found in {namespace}"

            for pod in pods:
                assert pod.status.phase == "Running", \
                    f"Pod {pod.metadata.name} is {pod.status.phase}"
                logger.info(f"{app}: {pod.metadata.name} is Running")

    def test_elk_pods_running(self, k8s_client, test_config):
        """Verify ELK stack pods are running (v2.0).

        Checks Elasticsearch, Logstash, Kibana, and Filebeat pods.
        """
        elk_apps = [
            "elasticsearch",
            "logstash",
            "kibana",
            "filebeat",
        ]

        namespace = test_config.observability_namespace

        for app in elk_apps:
            pods = k8s_client.get_pods(
                namespace=namespace,
                label_selector=f"app={app}"
            )
            # ELK is optional, so just warn if not found
            if len(pods) == 0:
                logger.warning(f"No {app} pods found - ELK stack may not be deployed")
                continue

            for pod in pods:
                assert pod.status.phase == "Running", \
                    f"ELK pod {pod.metadata.name} is {pod.status.phase}"
                logger.info(f"{app}: {pod.metadata.name} is Running")

    def test_persistent_volumes_bound(self, k8s_client, test_config):
        """Verify all PVCs are bound.

        Unbound PVCs indicate storage provisioning issues.
        """
        pvcs = k8s_client.list_pvcs(namespace=test_config.observability_namespace)

        if len(pvcs) == 0:
            logger.warning("No PVCs found in observability namespace")
            return

        for pvc in pvcs:
            assert pvc.status.phase == "Bound", \
                f"PVC {pvc.metadata.name} is {pvc.status.phase}, not Bound"
            logger.info(f"PVC {pvc.metadata.name}: Bound")

    def test_services_have_endpoints(self, k8s_client, test_config):
        """Verify all services have healthy endpoints.

        Services without endpoints cannot route traffic.
        """
        services = ["prometheus", "grafana"]
        namespace = test_config.observability_namespace

        for svc in services:
            endpoints = k8s_client.get_endpoints(name=svc, namespace=namespace)
            assert endpoints is not None, \
                f"No endpoints object for service {svc}"
            assert endpoints.subsets and len(endpoints.subsets) > 0, \
                f"Service {svc} has no active endpoints"
            logger.info(f"Service {svc}: Has active endpoints")

    @pytest.mark.smoke
    def test_namespace_exists(self, k8s_client, test_config):
        """Verify observability namespace exists.

        Basic smoke test for namespace presence.
        """
        namespaces = k8s_client.core_v1.list_namespace()
        ns_names = [ns.metadata.name for ns in namespaces.items]

        assert test_config.observability_namespace in ns_names, \
            f"Namespace {test_config.observability_namespace} not found"
        logger.info(f"Namespace {test_config.observability_namespace} exists")

    def test_no_failed_pods(self, k8s_client, test_config):
        """Check for failed pods in observability namespace.

        Failed pods indicate deployment or application issues.
        """
        pods = k8s_client.get_pods(namespace=test_config.observability_namespace)
        failed_pods = [
            pod.metadata.name for pod in pods
            if pod.status.phase == "Failed"
        ]

        assert len(failed_pods) == 0, \
            f"Found {len(failed_pods)} failed pods: {failed_pods}"
        logger.info("No failed pods in observability namespace")

    def test_no_pending_pods_long_running(self, k8s_client, test_config):
        """Check for pods stuck in Pending state.

        Long-pending pods indicate scheduling or resource issues.
        """
        from datetime import datetime, timezone

        pods = k8s_client.get_pods(namespace=test_config.observability_namespace)
        stuck_pods = []

        for pod in pods:
            if pod.status.phase == "Pending":
                # Check if pending for more than 5 minutes
                if pod.metadata.creation_timestamp:
                    age = datetime.now(timezone.utc) - pod.metadata.creation_timestamp
                    if age.total_seconds() > 300:  # 5 minutes
                        stuck_pods.append(pod.metadata.name)

        assert len(stuck_pods) == 0, \
            f"Pods stuck in Pending > 5min: {stuck_pods}"
        logger.info("No pods stuck in Pending state")

    def test_container_restarts_low(self, k8s_client, test_config):
        """Check for excessive container restarts.

        High restart counts indicate application instability.
        """
        pods = k8s_client.get_pods(namespace=test_config.observability_namespace)
        high_restart_pods = []

        for pod in pods:
            if pod.status.container_statuses:
                for container in pod.status.container_statuses:
                    if container.restart_count > 5:
                        high_restart_pods.append(
                            f"{pod.metadata.name}/{container.name}: {container.restart_count}"
                        )

        assert len(high_restart_pods) == 0, \
            f"Containers with high restart counts: {high_restart_pods}"
        logger.info("No excessive container restarts")


@pytest.mark.k8s
class TestKubernetesResources:
    """Kubernetes resource validation tests."""

    def test_gpu_resources_allocatable(self, k8s_client):
        """Verify GPU resources are allocatable on GPU nodes.

        Ensures nvidia.com/gpu resource is reported correctly.
        """
        gpu_nodes = k8s_client.list_gpu_nodes()

        if len(gpu_nodes) == 0:
            pytest.skip("No GPU nodes in cluster")

        for node in gpu_nodes:
            allocatable = node.status.allocatable
            gpu_count = int(allocatable.get("nvidia.com/gpu", 0))
            assert gpu_count > 0, \
                f"Node {node.metadata.name} reports 0 allocatable GPUs"
            logger.info(f"Node {node.metadata.name}: {gpu_count} GPUs allocatable")

    def test_sufficient_cpu_memory(self, k8s_client):
        """Verify nodes have sufficient CPU and memory.

        Basic resource availability check.
        """
        nodes = k8s_client.list_nodes()

        for node in nodes:
            allocatable = node.status.allocatable

            # Parse CPU (can be in cores or millicores)
            cpu = allocatable.get("cpu", "0")
            if cpu.endswith("m"):
                cpu_cores = int(cpu[:-1]) / 1000
            else:
                cpu_cores = int(cpu)

            # Parse memory (usually in Ki, Mi, Gi)
            memory = allocatable.get("memory", "0")
            memory_gi = _parse_memory_to_gi(memory)

            assert cpu_cores >= 2, \
                f"Node {node.metadata.name} has < 2 CPU cores"
            assert memory_gi >= 4, \
                f"Node {node.metadata.name} has < 4Gi memory"

            logger.info(f"Node {node.metadata.name}: {cpu_cores} CPUs, {memory_gi:.1f}Gi memory")


def _parse_memory_to_gi(memory_str: str) -> float:
    """Parse Kubernetes memory string to GiB."""
    if memory_str.endswith("Ki"):
        return int(memory_str[:-2]) / (1024 * 1024)
    elif memory_str.endswith("Mi"):
        return int(memory_str[:-2]) / 1024
    elif memory_str.endswith("Gi"):
        return int(memory_str[:-2])
    elif memory_str.endswith("Ti"):
        return int(memory_str[:-2]) * 1024
    else:
        return int(memory_str) / (1024 ** 3)
