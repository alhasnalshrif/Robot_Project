from volt.core.metrics import PerformanceMetrics


def test_benchmark_report_contains_real_rolling_statistics():
    metrics = PerformanceMetrics()
    for value in (10, 20, 30, 40):
        metrics.record('stt', value)
    metrics.record('planning', 5)
    report = metrics.benchmark_report()
    assert report['measurements']['stt'] == {'average_ms': 25.0, 'min_ms': 10, 'max_ms': 40, 'p95_ms': 40, 'samples': 4}
    assert {row['metric'] for row in report['summary']} == {'STT', 'Planning', 'Tool execution', 'TTS', 'Total response'}
