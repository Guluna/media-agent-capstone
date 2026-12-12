# Run report: `mock-demo`

> Mock run, no GPU: MockBackend and MockLLM with the course's baseline GPU times. It was killed
> after 60 GPU submits and resumed; every asset still has exactly one GPU job. Real numbers come
> from the Nebius run.

**Go / no-go: GO**

## SLO

| Metric | Value | Target | Pass |
|---|---|---|---|
| success_rate | 1.0 | ≥ 0.95 | ✅ |
| p95_seconds | 8.0 | ≤ 120.0 | ✅ |
| cost_per_accepted_usd | 0.0103 | ≤ 0.03 | ✅ |

## Throughput

- Records: 100 (plans accepted 100, rejected 0)
- Assets accepted: 210 / 210
- Resume: 95 finished steps skipped, 8 in-flight jobs recovered

## Cost

Total **$2.165**, cost per accepted asset **$0.0103** (LLM $0.0).

| Role | Accepted | GPU attempts | Fixed $ | Marginal $ | $ / accepted |
|---|---|---|---|---|---|
| image | 100 | 100 | 0.228 | 0.1901 | 0.0042 |
| speech | 100 | 100 | 0.1042 | 0.3441 | 0.0045 |
| video | 10 | 10 | 0.6213 | 0.6774 | 0.1299 |

## Costliest records

| Record | GPU $ | Asset seconds | Attempts |
|---|---|---|---|
| 2611.01426 | 0.0731 | 169.91 | 3 |
| 2611.01378 | 0.0731 | 169.91 | 3 |
| 2611.01427 | 0.0731 | 169.91 | 3 |
| 2611.01525 | 0.0731 | 169.91 | 3 |
| 2611.01457 | 0.0731 | 169.91 | 3 |
