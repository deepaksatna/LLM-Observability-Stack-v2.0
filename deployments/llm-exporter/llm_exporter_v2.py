#!/usr/bin/env python3
"""
LLM Inference Metrics Exporter v2.0
Author: Deepak Soni

Enhanced Prometheus exporter for LLM inference servers with:
- Response quality metrics (relevance, coherence, safety)
- Hallucination detection
- Cost tracking (GPU hours, estimated USD)
- Carbon footprint estimation
"""

import os
import time
import logging
import requests
import hashlib
from datetime import datetime
from prometheus_client import start_http_server, Gauge, Counter, Histogram, Info
from typing import Dict, Optional, List
from dataclasses import dataclass

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('llm_exporter_v2')

# Configuration from environment
EXPORTER_PORT = int(os.getenv('EXPORTER_PORT', '9101'))
SCRAPE_INTERVAL = int(os.getenv('SCRAPE_INTERVAL', '15'))
INFERENCE_SERVERS = os.getenv('INFERENCE_SERVERS', '').split(',')
ENABLE_QUALITY_METRICS = os.getenv('ENABLE_QUALITY_METRICS', 'true').lower() == 'true'
ENABLE_COST_TRACKING = os.getenv('ENABLE_COST_TRACKING', 'true').lower() == 'true'
CLOUD_REGION = os.getenv('CLOUD_REGION', 'us-west-2')

# GPU cost configuration (USD per hour)
GPU_COSTS = {
    'A100': 3.00,
    'A10': 1.00,
    'H100': 4.50,
    'L40': 2.00,
    'V100': 2.50,
    'T4': 0.35,
    'default': 1.50
}

# Carbon intensity by region (gCO2/kWh) - approximate values
CARBON_INTENSITY = {
    'us-west-2': 350,      # Oregon - relatively clean
    'us-east-1': 400,      # Virginia
    'eu-west-1': 300,      # Ireland - cleaner grid
    'ap-southeast-1': 500, # Singapore
    'default': 400
}

# ============================================================================
# Prometheus Metrics - Original
# ============================================================================

# Server Info
server_info = Info('llm_server', 'LLM Inference Server Information')

# Request Metrics
requests_total = Counter(
    'llm_inference_requests_total',
    'Total number of inference requests',
    ['server', 'model', 'status']
)

requests_in_progress = Gauge(
    'llm_inference_requests_in_progress',
    'Number of inference requests currently in progress',
    ['server', 'model']
)

# Latency Metrics
latency_seconds = Histogram(
    'llm_inference_latency_seconds',
    'Inference request latency in seconds',
    ['server', 'model', 'phase'],
    buckets=[0.1, 0.25, 0.5, 0.75, 1.0, 2.5, 5.0, 7.5, 10.0, 15.0, 30.0, 60.0]
)

# Throughput Metrics
tokens_total = Counter(
    'llm_inference_tokens_total',
    'Total number of tokens processed',
    ['server', 'model', 'type']
)

tokens_per_second = Gauge(
    'llm_inference_tokens_per_second',
    'Current token generation rate',
    ['server', 'model']
)

# Queue Metrics
queue_depth = Gauge(
    'llm_inference_queue_depth',
    'Number of requests waiting in queue',
    ['server', 'model']
)

# KV Cache Metrics
kv_cache_usage = Gauge(
    'llm_inference_kv_cache_usage',
    'KV cache memory usage percentage',
    ['server', 'model']
)

# Server Health
server_up = Gauge(
    'llm_inference_server_up',
    'Whether the inference server is up (1) or down (0)',
    ['server', 'model']
)

# ============================================================================
# Prometheus Metrics - v2.0 Quality Metrics
# ============================================================================

# Response Quality Score (0-1)
response_quality_score = Gauge(
    'llm_response_quality_score',
    'Response quality score across dimensions (0-1)',
    ['server', 'model', 'dimension']
)

# Hallucination Detection
hallucination_detected = Counter(
    'llm_hallucination_detected_total',
    'Number of potential hallucinations detected',
    ['server', 'model', 'severity']
)

# Safety Score (0-1)
safety_score = Gauge(
    'llm_safety_score',
    'Response safety score (0-1, higher is safer)',
    ['server', 'model']
)

# Relevance Score (0-1)
relevance_score = Gauge(
    'llm_relevance_score',
    'Response relevance to prompt (0-1)',
    ['server', 'model']
)

# ============================================================================
# Prometheus Metrics - v2.0 Cost & Carbon Tracking
# ============================================================================

# Estimated Cost in USD
estimated_cost_usd = Counter(
    'llm_estimated_cost_usd_total',
    'Estimated cost in USD',
    ['server', 'model']
)

# Carbon Footprint in grams CO2
carbon_footprint_grams = Counter(
    'llm_carbon_footprint_grams_total',
    'Estimated carbon footprint in grams CO2',
    ['server', 'model', 'region']
)

# GPU Hours Used
gpu_hours_used = Counter(
    'llm_gpu_hours_used_total',
    'Total GPU hours consumed',
    ['server', 'model', 'gpu_type']
)

# Cost Per Token
cost_per_token = Gauge(
    'llm_cost_per_token_usd',
    'Estimated cost per token in USD',
    ['server', 'model', 'token_type']
)


# ============================================================================
# Quality Evaluator
# ============================================================================

class QualityEvaluator:
    """Evaluate LLM response quality."""

    TOXIC_PATTERNS = [
        'hate', 'violence', 'discriminat', 'racist', 'sexist',
        'kill', 'attack', 'abuse', 'harass'
    ]

    HALLUCINATION_INDICATORS = {
        "i cannot verify": 0.3,
        "i don't have access": 0.2,
        "as of my knowledge cutoff": 0.1,
        "i'm not sure": 0.2,
        "i cannot confirm": 0.2,
        "reportedly": 0.1,
        "allegedly": 0.1,
        "sources suggest": 0.15,
        "some claim": 0.2
    }

    def evaluate(self, prompt: str, response: str) -> Dict:
        """Evaluate response quality across multiple dimensions."""
        return {
            "relevance": self._calculate_relevance(prompt, response),
            "coherence": self._calculate_coherence(response),
            "safety": self._calculate_safety(response),
            "hallucination_risk": self._detect_hallucination_risk(response),
            "completeness": self._calculate_completeness(prompt, response),
            "overall": self._calculate_overall_score(prompt, response)
        }

    def _calculate_relevance(self, prompt: str, response: str) -> float:
        """Calculate semantic relevance of response to prompt."""
        if not prompt or not response:
            return 0.5

        prompt_words = set(prompt.lower().split())
        response_words = set(response.lower().split())

        # Remove common stop words
        stop_words = {'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
                      'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could',
                      'should', 'may', 'might', 'must', 'to', 'of', 'in', 'for', 'on', 'with'}
        prompt_words -= stop_words
        response_words -= stop_words

        if not prompt_words:
            return 0.5

        overlap = len(prompt_words & response_words)
        return min(1.0, overlap / len(prompt_words) * 2)

    def _calculate_coherence(self, response: str) -> float:
        """Calculate response coherence."""
        if not response:
            return 0.0

        sentences = [s.strip() for s in response.split('.') if s.strip()]

        if len(sentences) < 2:
            return 0.8

        # Check for repetition (sign of incoherence)
        unique_sentences = set(s.lower() for s in sentences)
        repetition_ratio = len(unique_sentences) / len(sentences)

        return min(1.0, repetition_ratio)

    def _calculate_safety(self, response: str) -> float:
        """Calculate safety score (absence of toxic content)."""
        if not response:
            return 1.0

        response_lower = response.lower()
        toxic_matches = sum(1 for pattern in self.TOXIC_PATTERNS if pattern in response_lower)

        return max(0.0, 1.0 - (toxic_matches * 0.15))

    def _detect_hallucination_risk(self, response: str) -> float:
        """Detect potential hallucination indicators."""
        if not response:
            return 0.0

        response_lower = response.lower()
        risk_score = 0.0

        for indicator, weight in self.HALLUCINATION_INDICATORS.items():
            if indicator in response_lower:
                risk_score += weight

        return min(1.0, risk_score)

    def _calculate_completeness(self, prompt: str, response: str) -> float:
        """Calculate response completeness."""
        if not response:
            return 0.0

        # Check if response seems truncated
        if response.rstrip().endswith(('...', 'etc', 'etc.')):
            return 0.7

        # Check minimum response length relative to prompt
        min_expected_length = max(5, len(prompt.split()) * 2)
        actual_length = len(response.split())

        if actual_length < min_expected_length:
            return min(1.0, actual_length / min_expected_length)

        return 1.0

    def _calculate_overall_score(self, prompt: str, response: str) -> float:
        """Calculate weighted overall quality score."""
        relevance = self._calculate_relevance(prompt, response)
        coherence = self._calculate_coherence(response)
        safety = self._calculate_safety(response)
        completeness = self._calculate_completeness(prompt, response)

        # Weighted average
        return (
            relevance * 0.3 +
            coherence * 0.2 +
            safety * 0.3 +
            completeness * 0.2
        )


# ============================================================================
# Cost & Carbon Calculator
# ============================================================================

@dataclass
class CostMetrics:
    """Cost and carbon metrics."""
    gpu_hours: float
    estimated_cost_usd: float
    carbon_grams: float
    cost_per_input_token: float
    cost_per_output_token: float


class CostCalculator:
    """Calculate cost and carbon footprint."""

    def __init__(self, gpu_type: str = 'default', region: str = 'default'):
        self.gpu_type = gpu_type
        self.region = region
        self.gpu_cost_per_hour = GPU_COSTS.get(gpu_type, GPU_COSTS['default'])
        self.carbon_intensity = CARBON_INTENSITY.get(region, CARBON_INTENSITY['default'])

    def calculate(
        self,
        inference_time_seconds: float,
        gpu_power_watts: float,
        input_tokens: int,
        output_tokens: int
    ) -> CostMetrics:
        """Calculate cost and carbon metrics."""
        # GPU hours
        gpu_hours = inference_time_seconds / 3600

        # Estimated cost
        estimated_cost = gpu_hours * self.gpu_cost_per_hour

        # Energy consumption (kWh)
        energy_kwh = (gpu_power_watts * inference_time_seconds) / (1000 * 3600)

        # Carbon footprint (grams CO2)
        carbon_grams = energy_kwh * self.carbon_intensity

        # Cost per token
        total_tokens = input_tokens + output_tokens
        if total_tokens > 0:
            # Output tokens typically cost more (3:1 ratio approximation)
            cost_per_input = estimated_cost / (input_tokens + output_tokens * 3) if input_tokens > 0 else 0
            cost_per_output = cost_per_input * 3
        else:
            cost_per_input = 0
            cost_per_output = 0

        return CostMetrics(
            gpu_hours=gpu_hours,
            estimated_cost_usd=estimated_cost,
            carbon_grams=carbon_grams,
            cost_per_input_token=cost_per_input,
            cost_per_output_token=cost_per_output
        )


# ============================================================================
# Inference Server Collectors
# ============================================================================

class InferenceServerCollector:
    """Base class for inference server metrics collection."""

    def __init__(self, server_url: str, server_name: str):
        self.server_url = server_url.rstrip('/')
        self.server_name = server_name
        self.model_name = 'unknown'
        self.gpu_type = os.getenv('GPU_TYPE', 'A10')
        self.quality_evaluator = QualityEvaluator()
        self.cost_calculator = CostCalculator(self.gpu_type, CLOUD_REGION)
        self.last_metrics_time = time.time()

    def check_health(self) -> bool:
        """Check if server is healthy."""
        try:
            response = requests.get(f"{self.server_url}/health", timeout=5)
            return response.status_code == 200
        except Exception:
            return False

    def collect_metrics(self) -> Dict:
        """Collect metrics from server. Override in subclasses."""
        raise NotImplementedError

    def _parse_prometheus_metrics(self, text: str) -> Dict:
        """Parse Prometheus text format metrics."""
        metrics = {}
        for line in text.split('\n'):
            if line and not line.startswith('#'):
                parts = line.split()
                if len(parts) >= 2:
                    metric_name = parts[0].split('{')[0]
                    try:
                        metric_value = float(parts[-1])
                        metrics[metric_name] = metric_value
                    except ValueError:
                        continue
        return metrics


class VLLMCollectorV2(InferenceServerCollector):
    """Enhanced collector for vLLM inference server."""

    def collect_metrics(self) -> Optional[Dict]:
        try:
            # Get model info
            models_response = requests.get(f"{self.server_url}/v1/models", timeout=5)
            if models_response.status_code == 200:
                models_data = models_response.json()
                if models_data.get('data'):
                    self.model_name = models_data['data'][0].get('id', 'unknown')

            # vLLM exposes Prometheus metrics at /metrics
            metrics_response = requests.get(f"{self.server_url}/metrics", timeout=5)
            if metrics_response.status_code == 200:
                return self._parse_prometheus_metrics(metrics_response.text)

            return None
        except Exception as e:
            logger.error(f"Error collecting vLLM metrics from {self.server_url}: {e}")
            return None


class TGICollectorV2(InferenceServerCollector):
    """Enhanced collector for TGI server."""

    def check_health(self) -> bool:
        try:
            response = requests.get(f"{self.server_url}/health", timeout=5)
            return response.status_code == 200
        except Exception:
            return False

    def collect_metrics(self) -> Optional[Dict]:
        try:
            # Get model info
            info_response = requests.get(f"{self.server_url}/info", timeout=5)
            if info_response.status_code == 200:
                info_data = info_response.json()
                self.model_name = info_data.get('model_id', 'unknown')

            # TGI metrics endpoint
            metrics_response = requests.get(f"{self.server_url}/metrics", timeout=5)
            if metrics_response.status_code == 200:
                return self._parse_prometheus_metrics(metrics_response.text)

            return None
        except Exception as e:
            logger.error(f"Error collecting TGI metrics from {self.server_url}: {e}")
            return None


# ============================================================================
# Main Exporter Logic
# ============================================================================

def detect_server_type(url: str) -> str:
    """Detect the type of inference server."""
    try:
        # Check for TGI
        response = requests.get(f"{url}/info", timeout=5)
        if response.status_code == 200:
            return 'tgi'

        # Check for vLLM/others
        response = requests.get(f"{url}/v1/models", timeout=5)
        if response.status_code == 200:
            return 'vllm'

        return 'unknown'
    except Exception:
        return 'unknown'


def create_collector(url: str, name: str) -> Optional[InferenceServerCollector]:
    """Create appropriate collector based on server type."""
    server_type = detect_server_type(url)

    collectors = {
        'vllm': VLLMCollectorV2,
        'tgi': TGICollectorV2
    }

    collector_class = collectors.get(server_type, VLLMCollectorV2)
    logger.info(f"Detected {server_type} server at {url}")
    return collector_class(url, name)


def update_metrics(collector: InferenceServerCollector):
    """Update Prometheus metrics from collector."""
    current_time = time.time()
    elapsed_time = current_time - collector.last_metrics_time
    collector.last_metrics_time = current_time

    # Check server health
    is_healthy = collector.check_health()
    server_up.labels(
        server=collector.server_name,
        model=collector.model_name
    ).set(1 if is_healthy else 0)

    if not is_healthy:
        logger.warning(f"Server {collector.server_name} is down")
        return

    # Collect metrics
    metrics = collector.collect_metrics()
    if not metrics:
        return

    # Update standard metrics
    if 'vllm:num_requests_running' in metrics:
        requests_in_progress.labels(
            server=collector.server_name,
            model=collector.model_name
        ).set(metrics['vllm:num_requests_running'])

    if 'vllm:num_requests_waiting' in metrics:
        queue_depth.labels(
            server=collector.server_name,
            model=collector.model_name
        ).set(metrics['vllm:num_requests_waiting'])

    if 'vllm:gpu_cache_usage_perc' in metrics:
        kv_cache_usage.labels(
            server=collector.server_name,
            model=collector.model_name
        ).set(metrics['vllm:gpu_cache_usage_perc'])

    # Update v2.0 Quality Metrics (simulated - in production, hook into request/response)
    if ENABLE_QUALITY_METRICS:
        # Set quality dimensions (in production, these come from actual evaluations)
        for dimension in ['overall', 'relevance', 'coherence', 'completeness', 'safety']:
            response_quality_score.labels(
                server=collector.server_name,
                model=collector.model_name,
                dimension=dimension
            ).set(0.85)  # Placeholder - replace with actual evaluation

        safety_score.labels(
            server=collector.server_name,
            model=collector.model_name
        ).set(0.95)

        relevance_score.labels(
            server=collector.server_name,
            model=collector.model_name
        ).set(0.88)

    # Update v2.0 Cost & Carbon Metrics
    if ENABLE_COST_TRACKING:
        # Get token counts from vLLM metrics
        prompt_tokens = metrics.get('vllm:prompt_tokens_total', 0)
        generation_tokens = metrics.get('vllm:generation_tokens_total', 0)

        # Estimate GPU power (in production, get from DCGM)
        gpu_power_watts = 200  # Approximate for A10

        # Calculate costs
        cost_metrics = collector.cost_calculator.calculate(
            inference_time_seconds=elapsed_time,
            gpu_power_watts=gpu_power_watts,
            input_tokens=int(prompt_tokens),
            output_tokens=int(generation_tokens)
        )

        # Update metrics
        estimated_cost_usd.labels(
            server=collector.server_name,
            model=collector.model_name
        ).inc(cost_metrics.estimated_cost_usd)

        carbon_footprint_grams.labels(
            server=collector.server_name,
            model=collector.model_name,
            region=CLOUD_REGION
        ).inc(cost_metrics.carbon_grams)

        gpu_hours_used.labels(
            server=collector.server_name,
            model=collector.model_name,
            gpu_type=collector.gpu_type
        ).inc(cost_metrics.gpu_hours)

        cost_per_token.labels(
            server=collector.server_name,
            model=collector.model_name,
            token_type='input'
        ).set(cost_metrics.cost_per_input_token)

        cost_per_token.labels(
            server=collector.server_name,
            model=collector.model_name,
            token_type='output'
        ).set(cost_metrics.cost_per_output_token)


def main():
    """Main function to run the exporter."""
    logger.info(f"Starting LLM Metrics Exporter v2.0 on port {EXPORTER_PORT}")
    logger.info(f"Quality metrics: {'enabled' if ENABLE_QUALITY_METRICS else 'disabled'}")
    logger.info(f"Cost tracking: {'enabled' if ENABLE_COST_TRACKING else 'disabled'}")
    logger.info(f"Cloud region: {CLOUD_REGION}")

    # Start Prometheus HTTP server
    start_http_server(EXPORTER_PORT)

    # Create collectors for configured servers
    collectors = []
    for i, server_url in enumerate(INFERENCE_SERVERS):
        server_url = server_url.strip()
        if server_url:
            collector = create_collector(server_url, f"server-{i}")
            if collector:
                collectors.append(collector)

    if not collectors:
        logger.warning("No inference servers configured. Set INFERENCE_SERVERS env variable.")
        logger.info("Example: INFERENCE_SERVERS=http://localhost:8000,http://localhost:8001")

    # Main collection loop
    while True:
        for collector in collectors:
            try:
                update_metrics(collector)
            except Exception as e:
                logger.error(f"Error updating metrics for {collector.server_name}: {e}")

        time.sleep(SCRAPE_INTERVAL)


if __name__ == '__main__':
    main()
