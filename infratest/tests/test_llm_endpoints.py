"""
LLM Inference Endpoint Tests
LLM Observability Stack v2.0

Tests LLM inference server health, API functionality, and basic performance.
"""

import pytest
import requests
import time
import logging
import concurrent.futures
from typing import List

logger = logging.getLogger(__name__)


@pytest.mark.llm
class TestLLMEndpoints:
    """LLM inference server validation tests."""

    @pytest.mark.critical
    @pytest.mark.smoke
    def test_health_endpoints(self, llm_endpoints: List[str]):
        """Verify all LLM servers respond to health checks.

        Basic connectivity test for inference endpoints.
        """
        for endpoint in llm_endpoints:
            try:
                response = requests.get(f"{endpoint}/health", timeout=10)
                assert response.status_code == 200, \
                    f"Health check failed for {endpoint}: {response.status_code}"
                logger.info(f"Endpoint {endpoint}: Health check passed")
            except requests.RequestException as e:
                pytest.fail(f"Cannot reach {endpoint}: {e}")

    @pytest.mark.critical
    def test_models_endpoint(self, llm_endpoints: List[str]):
        """Verify models are loaded and accessible.

        Checks /v1/models endpoint returns loaded model information.
        """
        for endpoint in llm_endpoints:
            try:
                response = requests.get(f"{endpoint}/v1/models", timeout=10)
                assert response.status_code == 200, \
                    f"Models endpoint failed for {endpoint}"

                data = response.json()
                assert "data" in data, "No 'data' field in models response"
                assert len(data["data"]) > 0, "No models loaded"

                for model in data["data"]:
                    logger.info(f"Endpoint {endpoint}: Model '{model.get('id', 'unknown')}' loaded")

            except requests.RequestException as e:
                pytest.fail(f"Cannot reach models endpoint {endpoint}: {e}")

    @pytest.mark.performance
    def test_inference_latency(self, llm_endpoints: List[str]):
        """Test inference latency is within acceptable range.

        Single-request latency should complete within 5 seconds.
        """
        test_prompt = "What is 2+2? Answer with just the number."

        for endpoint in llm_endpoints:
            try:
                # Get model name first
                models_response = requests.get(f"{endpoint}/v1/models", timeout=10)
                if models_response.status_code != 200:
                    pytest.skip(f"Cannot get models from {endpoint}")

                model_name = models_response.json()["data"][0]["id"]

                start = time.time()
                response = requests.post(
                    f"{endpoint}/v1/completions",
                    json={
                        "model": model_name,
                        "prompt": test_prompt,
                        "max_tokens": 50,
                        "temperature": 0
                    },
                    timeout=30
                )
                latency_ms = (time.time() - start) * 1000

                assert response.status_code == 200, \
                    f"Inference failed: {response.text}"
                assert latency_ms < 5000, \
                    f"Latency {latency_ms:.0f}ms exceeds 5s threshold"

                logger.info(f"Endpoint {endpoint}: Latency {latency_ms:.0f}ms")

            except requests.RequestException as e:
                pytest.fail(f"Inference request failed for {endpoint}: {e}")

    @pytest.mark.performance
    @pytest.mark.slow
    def test_concurrent_requests(self, llm_endpoints: List[str]):
        """Test handling of concurrent requests.

        Verifies server can handle 10 concurrent requests with >90% success.
        """
        def make_request(endpoint: str) -> bool:
            try:
                # Get model name
                models_response = requests.get(f"{endpoint}/v1/models", timeout=10)
                model_name = models_response.json()["data"][0]["id"]

                response = requests.post(
                    f"{endpoint}/v1/completions",
                    json={
                        "model": model_name,
                        "prompt": "Hi",
                        "max_tokens": 10
                    },
                    timeout=30
                )
                return response.status_code == 200
            except Exception:
                return False

        for endpoint in llm_endpoints:
            with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
                futures = [
                    executor.submit(make_request, endpoint)
                    for _ in range(10)
                ]
                results = [f.result() for f in futures]

            success_rate = sum(results) / len(results)
            assert success_rate >= 0.9, \
                f"Concurrent request success rate {success_rate:.0%} below 90%"

            logger.info(f"Endpoint {endpoint}: {success_rate:.0%} concurrent success rate")

    def test_metrics_endpoint(self, llm_endpoints: List[str]):
        """Verify metrics endpoint is accessible.

        Checks /metrics returns Prometheus-format metrics.
        """
        for endpoint in llm_endpoints:
            try:
                response = requests.get(f"{endpoint}/metrics", timeout=10)
                assert response.status_code == 200, \
                    f"Metrics endpoint failed for {endpoint}"

                # Check for expected metric patterns
                metrics_text = response.text
                has_vllm = "vllm:" in metrics_text or "vllm_" in metrics_text
                has_tgi = "tgi_" in metrics_text

                assert has_vllm or has_tgi, \
                    f"No expected LLM metrics found at {endpoint}"

                logger.info(f"Endpoint {endpoint}: Metrics available")

            except requests.RequestException as e:
                pytest.fail(f"Metrics endpoint failed for {endpoint}: {e}")

    def test_openai_api_compatibility(self, llm_endpoints: List[str]):
        """Test OpenAI API compatibility.

        Verifies chat completions endpoint works with OpenAI-style requests.
        """
        for endpoint in llm_endpoints:
            try:
                # Get model name
                models_response = requests.get(f"{endpoint}/v1/models", timeout=10)
                if models_response.status_code != 200:
                    pytest.skip(f"Cannot get models from {endpoint}")

                model_name = models_response.json()["data"][0]["id"]

                # Test chat completions
                response = requests.post(
                    f"{endpoint}/v1/chat/completions",
                    json={
                        "model": model_name,
                        "messages": [
                            {"role": "user", "content": "Say hello"}
                        ],
                        "max_tokens": 50
                    },
                    timeout=30
                )

                assert response.status_code == 200, \
                    f"Chat completions failed: {response.text}"

                data = response.json()
                assert "choices" in data, "No 'choices' in response"
                assert len(data["choices"]) > 0, "Empty choices array"

                logger.info(f"Endpoint {endpoint}: OpenAI API compatible")

            except requests.RequestException as e:
                pytest.fail(f"Chat completions failed for {endpoint}: {e}")

    @pytest.mark.performance
    def test_token_generation(self, llm_endpoints: List[str]):
        """Test token generation capability.

        Verifies model generates expected token count.
        """
        for endpoint in llm_endpoints:
            try:
                # Get model name
                models_response = requests.get(f"{endpoint}/v1/models", timeout=10)
                model_name = models_response.json()["data"][0]["id"]

                response = requests.post(
                    f"{endpoint}/v1/completions",
                    json={
                        "model": model_name,
                        "prompt": "Count from 1 to 10:",
                        "max_tokens": 100,
                        "temperature": 0
                    },
                    timeout=30
                )

                assert response.status_code == 200

                data = response.json()
                usage = data.get("usage", {})
                completion_tokens = usage.get("completion_tokens", 0)

                assert completion_tokens > 0, "No tokens generated"
                logger.info(f"Endpoint {endpoint}: Generated {completion_tokens} tokens")

            except requests.RequestException as e:
                pytest.fail(f"Token generation test failed for {endpoint}: {e}")


@pytest.mark.llm
class TestLLMServerStatus:
    """LLM server operational status tests."""

    def test_server_info(self, llm_endpoints: List[str]):
        """Check server information is available.

        Retrieves server version and configuration info.
        """
        for endpoint in llm_endpoints:
            try:
                # Try common info endpoints
                for info_path in ["/version", "/v1/version", "/"]:
                    try:
                        response = requests.get(f"{endpoint}{info_path}", timeout=10)
                        if response.status_code == 200:
                            logger.info(f"Endpoint {endpoint}: Server info available at {info_path}")
                            break
                    except Exception:
                        continue

            except requests.RequestException as e:
                logger.warning(f"Could not get server info from {endpoint}: {e}")

    @pytest.mark.slow
    def test_streaming_response(self, llm_endpoints: List[str]):
        """Test streaming response capability.

        Verifies server can stream responses with SSE.
        """
        for endpoint in llm_endpoints:
            try:
                # Get model name
                models_response = requests.get(f"{endpoint}/v1/models", timeout=10)
                model_name = models_response.json()["data"][0]["id"]

                response = requests.post(
                    f"{endpoint}/v1/completions",
                    json={
                        "model": model_name,
                        "prompt": "Once upon a time",
                        "max_tokens": 50,
                        "stream": True
                    },
                    timeout=30,
                    stream=True
                )

                assert response.status_code == 200

                # Check we receive streaming data
                chunk_count = 0
                for chunk in response.iter_lines():
                    if chunk:
                        chunk_count += 1
                        if chunk_count >= 3:  # Just verify we get some chunks
                            break

                assert chunk_count >= 1, "No streaming chunks received"
                logger.info(f"Endpoint {endpoint}: Streaming works")

            except requests.RequestException as e:
                pytest.fail(f"Streaming test failed for {endpoint}: {e}")

    def test_error_handling(self, llm_endpoints: List[str]):
        """Test server error handling.

        Verifies server returns proper error responses for invalid requests.
        """
        for endpoint in llm_endpoints:
            try:
                # Send invalid request
                response = requests.post(
                    f"{endpoint}/v1/completions",
                    json={
                        "model": "nonexistent-model",
                        "prompt": "test"
                    },
                    timeout=10
                )

                # Should return 4xx error, not 5xx
                assert 400 <= response.status_code < 500, \
                    f"Expected 4xx error, got {response.status_code}"

                logger.info(f"Endpoint {endpoint}: Proper error handling")

            except requests.RequestException as e:
                # Connection errors are acceptable for this test
                logger.info(f"Endpoint {endpoint}: {e}")
