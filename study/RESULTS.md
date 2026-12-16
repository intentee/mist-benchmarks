# RTX 5090 results · 16 December 2026

[Methods](METHODS.md) · [Raw data](raw/) · [Verify](../README.md)

## Public JevBench-Hard

Published Jev 1.13.0 score · 81/111. HTTP and escalation failures count as wrong.

| Mode | Correct | Accuracy | Errors | Only Mist | Only Jev | Exact p | Adjusted p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fast | 85/111 | 76.6% | 0 | 13 | 9 | 0.52347 | 1 |
| Balanced | 90/111 | 81.1% | 0 | 15 | 6 | 0.078354 | 0.23506 |
| Enhanced Thinking | 109/111 | 98.2% | 1 | 29 | 1 | 5.7742e-08 | 1.7323e-07 |

**Enhanced Thinking** · 43 correct without review · 45 stayed correct · 21 corrected · 1 failed · 1 regressed

## Streaming completions · original

762 timed requests per configuration. Median output tokens/s. Percentages compare Mist with the faster vLLM configuration at each load.

| Clients | Mist | vLLM | vLLM+MTP | Basalt | Change | Paired range |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 295.5 | 162.2 | 356.9 | 543.0 | -17.2% | -18.7% to -16.2% |
| 2 | 452.5 | 287.0 | 607.5 | 867.0 | -25.5% | -30.2% to -22.2% |
| 4 | 724.1 | 530.6 | 1,035.3 | 1,251.6 | -30.1% | -30.2% to -30.0% |
| 8 | 1,048.7 | 912.7 | 1,322.2 | 1,769.8 | -20.7% | -23.3% to -18.9% |
| 16 | 2,106.3 | 1,592.5 | 1,358.8 | 2,503.4 | +32.3% | +27.4% to +33.4% |
| 32 | 3,386.9 | 2,636.8 | 1,406.9 | 3,088.0 | +28.4% | +27.5% to +28.5% |
| 64 | 4,839.1 | 3,068.5 | 1,402.8 | 3,180.1 | +57.7% | +57.1% to +58.7% |

<details>
<summary>Request latency in milliseconds</summary>

| Server | Clients | Median | Median time to first text | p95 |
| --- | ---: | ---: | ---: | ---: |
| Mist | 1 | 426.4 | 41.4 | 451.6 |
| Mist | 2 | 563.9 | 48.9 | 583.0 |
| Mist | 4 | 693.8 | 51.3 | 770.9 |
| Mist | 8 | 950.6 | 61.5 | 1,047.8 |
| Mist | 16 | 910.8 | 75.4 | 1,070.4 |
| Mist | 32 | 1,132.5 | 95.0 | 1,306.2 |
| Mist | 64 | 1,577.2 | 126.6 | 1,893.9 |
| vLLM | 1 | 789.3 | 32.7 | 801.9 |
| vLLM | 2 | 889.7 | 41.9 | 897.2 |
| vLLM | 4 | 965.5 | 76.6 | 970.9 |
| vLLM | 8 | 1,123.3 | 75.9 | 1,130.6 |
| vLLM | 16 | 1,295.0 | 81.1 | 1,303.2 |
| vLLM | 32 | 1,545.3 | 94.0 | 1,590.6 |
| vLLM | 64 | 1,863.5 | 155.4 | 3,627.1 |
| vLLM+MTP | 1 | 346.0 | 35.0 | 381.9 |
| vLLM+MTP | 2 | 411.8 | 37.2 | 455.4 |
| vLLM+MTP | 4 | 479.2 | 46.8 | 552.5 |
| vLLM+MTP | 8 | 558.9 | 58.7 | 1,024.6 |
| vLLM+MTP | 16 | 1,197.1 | 690.5 | 1,613.6 |
| vLLM+MTP | 32 | 2,711.8 | 2,212.6 | 3,064.3 |
| vLLM+MTP | 64 | 5,508.8 | 5,008.7 | 5,901.0 |
| Basalt | 1 | 231.7 | 73.5 | 263.3 |
| Basalt | 2 | 294.5 | 78.1 | 326.2 |
| Basalt | 4 | 384.1 | 110.7 | 449.6 |
| Basalt | 8 | 534.9 | 148.4 | 675.8 |
| Basalt | 16 | 789.2 | 288.0 | 899.5 |
| Basalt | 32 | 1,281.8 | 533.4 | 1,436.1 |
| Basalt | 64 | 2,506.5 | 1,101.3 | 2,829.3 |

</details>

## Streaming completions · repeat

2,736 timed requests per configuration. Median output tokens/s. Percentages compare Mist with the faster vLLM configuration at each load.

| Clients | Mist | vLLM | vLLM+MTP | Change | Paired range |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 295.5 | 163.2 | 385.8 | -23.4% | -27.1% to -19.2% |
| 2 | 467.6 | 283.5 | 623.9 | -25.1% | -27.4% to -23.4% |
| 4 | 732.3 | 523.2 | 1,056.9 | -30.7% | -32.8% to -29.1% |
| 8 | 1,052.1 | 912.3 | 1,334.0 | -21.1% | -24.2% to -17.5% |
| 16 | 2,112.7 | 1,594.6 | 1,348.3 | +32.5% | +30.6% to +34.1% |
| 32 | 3,406.3 | 2,665.3 | 1,400.6 | +27.8% | +24.6% to +30.9% |
| 44 | 3,948.7 | 3,099.6 | 1,412.4 | +27.4% | +24.5% to +31.3% |
| 64 | 4,820.7 | 3,030.5 | 1,411.8 | +59.1% | +56.8% to +61.6% |

Exact output matches

- Mist vs vLLM · 94/2,736
- Mist vs vLLM+MTP · 83/2,736
- vLLM vs vLLM+MTP · 79/2,736

<details>
<summary>Request latency in milliseconds</summary>

| Server | Clients | Median | Median time to first text | p95 |
| --- | ---: | ---: | ---: | ---: |
| Mist | 1 | 425.1 | 41.2 | 484.8 |
| Mist | 2 | 539.9 | 43.3 | 592.6 |
| Mist | 4 | 681.7 | 50.7 | 758.4 |
| Mist | 8 | 940.1 | 61.5 | 1,044.2 |
| Mist | 16 | 927.2 | 78.8 | 1,042.2 |
| Mist | 32 | 1,127.2 | 100.3 | 1,318.8 |
| Mist | 44 | 1,352.7 | 110.7 | 1,602.3 |
| Mist | 64 | 1,584.3 | 126.2 | 1,932.2 |
| vLLM | 1 | 783.9 | 19.8 | 791.0 |
| vLLM | 2 | 902.2 | 39.0 | 910.5 |
| vLLM | 4 | 978.8 | 76.0 | 984.0 |
| vLLM | 8 | 1,122.0 | 76.6 | 1,132.4 |
| vLLM | 16 | 1,286.3 | 79.7 | 1,306.3 |
| vLLM | 32 | 1,524.9 | 100.1 | 1,583.0 |
| vLLM | 44 | 1,808.6 | 148.7 | 1,849.7 |
| vLLM | 64 | 1,893.1 | 157.0 | 3,688.3 |
| vLLM+MTP | 1 | 339.8 | 27.3 | 363.5 |
| vLLM+MTP | 2 | 403.7 | 31.0 | 434.2 |
| vLLM+MTP | 4 | 468.8 | 47.8 | 510.1 |
| vLLM+MTP | 8 | 560.1 | 72.8 | 1,000.0 |
| vLLM+MTP | 16 | 1,205.9 | 703.7 | 1,612.1 |
| vLLM+MTP | 32 | 2,694.6 | 2,207.3 | 3,094.7 |
| vLLM+MTP | 44 | 3,737.2 | 3,241.8 | 4,123.6 |
| vLLM+MTP | 64 | 5,527.0 | 5,018.0 | 5,883.2 |

</details>

## Mist runtime check

Median output tokens/s and exact matches against the first run.

| Start | 1 client | 8 clients | 32 clients | 64 clients | Matched texts |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1-native | 295.3 | 1,050.8 | 3,396.0 | 4,851.7 | 630/630 |
| 2-container | 295.4 | 1,054.1 | 3,403.3 | 4,844.2 | 630/630 |
| 3-container | 295.2 | 1,051.6 | 3,391.9 | 4,850.3 | 630/630 |
| 4-native | 295.2 | 1,052.3 | 3,365.9 | 4,865.6 | 630/630 |
