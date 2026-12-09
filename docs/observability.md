# ShelfWatch Observability, Metrics, and SLI/SLO

## Structured Logging
Every HTTP request is logged as a single-line JSON object to stdout (`shelfwatch` logger) containing:
- `event`: `"http_request"`
- `method`: HTTP method
- `path`: Request path
- `status`: HTTP status code
- `duration_ms`: Request duration in milliseconds

## Prometheus Metrics (`/metrics`)
- `shelfwatch_http_requests_total{method, path, status}` — Total HTTP requests
- `shelfwatch_http_errors_total{method, path, status}` — Total HTTP error responses (`status >= 400`)
- `shelfwatch_http_request_duration_seconds{method, path}` — Request latency histogram
- `shelfwatch_stock_movements_total{operation}` — Stock movements (`add` / `remove`)
- `shelfwatch_alerts_total{alert_type}` — Alerts triggered (`critical_low` / `recently_restocked`)

Configuration files:
- Prometheus scrape config: `monitoring/prometheus/prometheus.yml`
- Grafana dashboard: `monitoring/grafana/dashboards/shelfwatch.json`

## SLI / SLO Targets
| Service Level Indicator (SLI) | PromQL Expression | SLO Target |
| --- | --- | --- |
| Successful HTTP requests | `1 - (sum(rate(shelfwatch_http_errors_total[5m])) / clamp_min(sum(rate(shelfwatch_http_requests_total[5m])), 1))` | `>= 99%` |
| API response time (p95) | `histogram_quantile(0.95, sum(rate(shelfwatch_http_request_duration_seconds_bucket[5m])) by (le)) * 1000` | `< 500 ms` |
| Availability (`/health` & `/ready`) | `avg_over_time(up{job="shelfwatch-api"}[5m])` | `>= 99%` |
