"""
Performance Regression Tests
LLM Observability Stack v2.0

Tests performance metrics against baseline to detect regressions.
"""

import pytest
import logging
from typing import Dict

logger = logging.getLogger(__name__)


@pytest.mark.performance
class TestPerformanceRegression:
    """Performance regression detection tests."""

    def test_inference_latency_p99_regression(self, prometheus_client, baseline_metrics: Dict):
        """Check P99 latency hasn't regressed from baseline.

        Allows 20% regression before failing.
        """
        if prometheus_client is None:
            pytest.skip("Prometheus not available")

        # Query P99 latency
        current_p99 = prometheus_client.query(
            'histogram_quantile(0.99, rate(vllm:e2e_request_latency_seconds_bucket[5m]))'
        )

        if current_p99 is None:
            # Try alternative metric name
            current_p99 = prometheus_client.query(
                'histogram_quantile(0.99, sum(rate(vllm:e2e_request_latency_seconds_bucket[5m])) by (le))'
            )

        if current_p99 is None:
            pytest.skip("No latency metrics available")

        baseline_p99 = baseline_metrics.get("latency_p99", 5.0)
        regression_threshold = 1.2  # 20% regression allowed

        assert current_p99 <= baseline_p99 * regression_threshold, \
            f"P99 latency regression: {current_p99:.2f}s vs baseline {baseline_p99:.2f}s (+{((current_p99/baseline_p99)-1)*100:.0f}%)"

        logger.info(f"P99 Latency: {current_p99:.2f}s (baseline: {baseline_p99:.2f}s)")

    def test_throughput_regression(self, prometheus_client, baseline_metrics: Dict):
        """Check throughput hasn't regressed from baseline.

        Allows 20% regression before failing.
        """
        if prometheus_client is None:
            pytest.skip("Prometheus not available")

        current_throughput = prometheus_client.query(
            'sum(rate(vllm:generation_tokens_total[5m]))'
        )

        if current_throughput is None:
            pytest.skip("No throughput metrics available")

        baseline_throughput = baseline_metrics.get("throughput_tokens_per_sec", 100)
        regression_threshold = 0.8  # 20% regression allowed

        assert current_throughput >= baseline_throughput * regression_threshold, \
            f"Throughput regression: {current_throughput:.0f} tok/s vs baseline {baseline_throughput:.0f} (-{(1-(current_throughput/baseline_throughput))*100:.0f}%)"

        logger.info(f"Throughput: {current_throughput:.0f} tok/s (baseline: {baseline_throughput:.0f})")

    def test_gpu_utilization_efficiency(self, prometheus_client, baseline_metrics: Dict):
        """Check GPU utilization is within expected range.

        During active inference, expect minimum utilization.
        """
        if prometheus_client is None:
            pytest.skip("Prometheus not available")

        gpu_util = prometheus_client.query(
            'avg(DCGM_FI_DEV_GPU_UTIL)'
        )

        if gpu_util is None:
            pytest.skip("No GPU utilization metrics available")

        min_utilization = baseline_metrics.get("gpu_utilization_min", 30)

        # Only check if there's active workload
        running_requests = prometheus_client.query(
            'sum(vllm:num_requests_running)'
        )

        if running_requests and running_requests > 0:
            assert gpu_util > min_utilization, \
                f"Low GPU utilization during active workload: {gpu_util:.1f}% (expected >{min_utilization}%)"

        logger.info(f"GPU Utilization: {gpu_util:.1f}%")

    def test_kv_cache_efficiency(self, prometheus_client, baseline_metrics: Dict):
        """Check KV cache is being used efficiently.

        Cache should be utilized but not exhausted.
        """
        if prometheus_client is None:
            pytest.skip("Prometheus not available")

        cache_usage = prometheus_client.query(
            'avg(vllm:gpu_cache_usage_perc) * 100'
        )

        if cache_usage is None:
            cache_usage = prometheus_client.query(
                'vllm:gpu_cache_usage_perc * 100'
            )

        if cache_usage is None:
            pytest.skip("No KV cache metrics available")

        max_cache = baseline_metrics.get("kv_cache_usage_max", 95)

        assert cache_usage < max_cache, \
            f"KV cache usage {cache_usage:.1f}% exceeds {max_cache}% threshold (risk of OOM)"

        logger.info(f"KV Cache Usage: {cache_usage:.1f}%")

    def test_request_queue_depth(self, prometheus_client):
        """Check request queue is not backlogged.

        Large queue indicates insufficient capacity.
        """
        if prometheus_client is None:
            pytest.skip("Prometheus not available")

        waiting_requests = prometheus_client.query(
            'sum(vllm:num_requests_waiting)'
        )

        if waiting_requests is None:
            pytest.skip("No queue metrics available")

        # Allow some queuing, but not excessive
        max_queue_depth = 50

        assert waiting_requests <= max_queue_depth, \
            f"Request queue backlog: {waiting_requests:.0f} waiting (threshold: {max_queue_depth})"

        logger.info(f"Queue Depth: {waiting_requests:.0f} waiting requests")

    def test_time_to_first_token(self, prometheus_client):
        """Check Time to First Token (TTFT) performance.

        TTFT is critical for user-perceived latency.
        """
        if prometheus_client is None:
            pytest.skip("Prometheus not available")

        ttft_p50 = prometheus_client.query(
            'histogram_quantile(0.5, rate(vllm:time_to_first_token_seconds_bucket[5m]))'
        )

        if ttft_p50 is None:
            pytest.skip("No TTFT metrics available")

        # TTFT should be under 1 second for good UX
        max_ttft = 1.0

        assert ttft_p50 <= max_ttft, \
            f"TTFT too high: {ttft_p50:.2f}s (threshold: {max_ttft}s)"

        logger.info(f"TTFT P50: {ttft_p50:.2f}s")

    def test_time_per_output_token(self, prometheus_client):
        """Check Time Per Output Token (TPOT) performance.

        TPOT affects streaming responsiveness.
        """
        if prometheus_client is None:
            pytest.skip("Prometheus not available")

        tpot_avg = prometheus_client.query(
            'rate(vllm:time_per_output_token_seconds_sum[5m]) / rate(vllm:time_per_output_token_seconds_count[5m])'
        )

        if tpot_avg is None:
            pytest.skip("No TPOT metrics available")

        # TPOT should be under 100ms for smooth streaming
        max_tpot = 0.1

        assert tpot_avg <= max_tpot, \
            f"TPOT too high: {tpot_avg*1000:.1f}ms (threshold: {max_tpot*1000}ms)"

        logger.info(f"TPOT Average: {tpot_avg*1000:.1f}ms")


@pytest.mark.performance
class TestResourceEfficiency:
    """Resource efficiency tests."""

    def test_gpu_memory_efficiency(self, prometheus_client):
        """Check GPU memory is being used efficiently.

        Memory should be allocated but not wasted.
        """
        if prometheus_client is None:
            pytest.skip("Prometheus not available")

        memory_used = prometheus_client.query(
            'sum(DCGM_FI_DEV_FB_USED)'
        )
        memory_total = prometheus_client.query(
            'sum(DCGM_FI_DEV_FB_TOTAL)'
        )

        if memory_used is None or memory_total is None or memory_total == 0:
            pytest.skip("No GPU memory metrics available")

        memory_pct = (memory_used / memory_total) * 100

        # Should use between 20% and 95% of GPU memory
        assert 20 < memory_pct < 95, \
            f"GPU memory usage outside optimal range: {memory_pct:.1f}%"

        logger.info(f"GPU Memory: {memory_pct:.1f}% used ({memory_used/1e9:.1f}GB / {memory_total/1e9:.1f}GB)")

    def test_preemption_rate(self, prometheus_client):
        """Check preemption rate is acceptable.

        High preemption indicates memory pressure or inefficient batching.
        """
        if prometheus_client is None:
            pytest.skip("Prometheus not available")

        preemptions = prometheus_client.query(
            'rate(vllm:num_preemptions_total[5m]) * 60'  # Per minute
        )

        if preemptions is None:
            pytest.skip("No preemption metrics available")

        # Allow some preemptions but not excessive
        max_preemptions_per_min = 10

        assert preemptions <= max_preemptions_per_min, \
            f"High preemption rate: {preemptions:.1f}/min (threshold: {max_preemptions_per_min})"

        logger.info(f"Preemption Rate: {preemptions:.1f}/min")

    def test_request_success_rate(self, prometheus_client):
        """Check request success rate is acceptable.

        High failure rate indicates issues with the inference server.
        """
        if prometheus_client is None:
            pytest.skip("Prometheus not available")

        success = prometheus_client.query(
            'rate(vllm:request_success_total[5m])'
        )
        total = prometheus_client.query(
            'rate(vllm:request_total[5m])'
        )

        if success is None or total is None or total == 0:
            pytest.skip("No request metrics available")

        success_rate = (success / total) * 100

        # Expect at least 99% success rate
        min_success_rate = 99.0

        assert success_rate >= min_success_rate, \
            f"Low success rate: {success_rate:.1f}% (threshold: {min_success_rate}%)"

        logger.info(f"Request Success Rate: {success_rate:.1f}%")
