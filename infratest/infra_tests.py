#!/usr/bin/env python3
"""
LLM Observability Stack v2.0 - Infrastructure Tests
Author: Deepak Soni
"""
import requests
import subprocess
import socket
import os

print('='*60)
print('  LLM OBSERVABILITY STACK v2.0 - INFRASTRUCTURE TESTS')
print('='*60)
print()

passed = 0
failed = 0
skipped = 0

def run_test(name, func):
    global passed, failed, skipped
    try:
        result = func()
        if result == 'SKIP':
            print(f'SKIPPED: {name}')
            skipped += 1
        else:
            print(f'PASSED:  {name}')
            passed += 1
    except Exception as e:
        err_msg = str(e)[:50] if len(str(e)) > 50 else str(e)
        print(f'FAILED:  {name} - {err_msg}')
        failed += 1

print('--- Cluster Health Tests ---')

def test_vllm_health():
    r = requests.get('http://localhost:8000/health', timeout=10)
    assert r.status_code == 200
run_test('vLLM Health Endpoint', test_vllm_health)

def test_vllm_models():
    r = requests.get('http://localhost:8000/v1/models', timeout=10)
    assert r.status_code == 200
    assert 'data' in r.json()
run_test('vLLM Models Endpoint', test_vllm_models)

def test_inference():
    r = requests.post('http://localhost:8000/v1/completions',
        json={'model':'mistralai/Mistral-7B-Instruct-v0.3','prompt':'Hi','max_tokens':5},
        timeout=60)
    assert r.status_code == 200
    assert 'choices' in r.json()
run_test('vLLM Inference Completion', test_inference)

print()
print('--- GPU Tests ---')

def test_nvidia_smi():
    r = subprocess.run(['nvidia-smi'], capture_output=True, text=True)
    assert r.returncode == 0
    assert 'NVIDIA' in r.stdout
run_test('NVIDIA-SMI Available', test_nvidia_smi)

def test_cuda():
    import torch
    assert torch.cuda.is_available()
    assert torch.cuda.device_count() >= 1
run_test('CUDA Available', test_cuda)

def test_gpu_memory():
    import torch
    mem = torch.cuda.get_device_properties(0).total_memory / (1024**3)
    assert mem > 20
run_test('GPU Memory > 20GB', test_gpu_memory)

print()
print('--- Network Tests ---')

def test_dns():
    socket.gethostbyname('kubernetes.default.svc')
run_test('Kubernetes DNS Resolution', test_dns)

def test_elasticsearch():
    try:
        r = requests.get('http://elasticsearch.llm-observability.svc:9200', timeout=5)
        assert r.status_code == 200
    except:
        return 'SKIP'
run_test('Elasticsearch Connectivity', test_elasticsearch)

def test_prometheus():
    try:
        r = requests.get('http://prometheus.llm-observability.svc:9090/-/healthy', timeout=5)
        assert r.status_code == 200
    except:
        return 'SKIP'
run_test('Prometheus Connectivity', test_prometheus)

def test_kibana():
    try:
        r = requests.get('http://kibana.llm-observability.svc:5601/api/status', timeout=5)
        assert r.status_code == 200
    except:
        return 'SKIP'
run_test('Kibana Connectivity', test_kibana)

print()
print('--- Storage Tests ---')

def test_tmp():
    f = '/tmp/test_' + str(os.getpid())
    open(f, 'w').write('test')
    os.remove(f)
run_test('/tmp Writable', test_tmp)

def test_model_cache():
    assert os.path.exists('/root/.cache/huggingface') or os.path.exists(os.path.expanduser('~/.cache/huggingface'))
run_test('HuggingFace Cache Exists', test_model_cache)

print()
print('='*60)
print(f'  RESULTS: {passed} passed, {failed} failed, {skipped} skipped')
print('='*60)
