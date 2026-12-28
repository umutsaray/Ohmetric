# Self-citation validation (100 journals, articles only)

| Estimator | Spearman with full set | Median abs. error (pts) | 90th pct abs. error (pts) |
|---|---|---|---|
| 20 newest | 0.887 [0.83, 0.92] | 0.41 | 1.92 |
| random 20 | 0.892 [0.85, 0.92] | 0.43 | 1.76 |
| random 30 | 0.930 [0.90, 0.95] | 0.34 | 1.30 |
| random 50 | 0.966 [0.95, 0.97] | 0.19 | 0.86 |
| random 100 | 0.993 [0.99, 1.00] | 0.00 | 0.33 |

Bland-Altman, random 50 vs full: mean difference +0.22 pts, 95% limits of agreement -0.96 to +1.39 pts.
Distinct cited works vs all citation links: Spearman 0.968.
Incoming self-citation 2025 (96 journals): median 2.4%, p90 11.7%, max 32.0%; Spearman with outgoing 0.644.
