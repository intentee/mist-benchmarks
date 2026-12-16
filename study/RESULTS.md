# Recomputed results

## Public JevBench-Hard

Jev 1.13.0 had 81/111 correct. HTTP and escalation failures count as incorrect.

| Mode | Correct | Accuracy | Errors | Wins vs Jev | Losses | Exact p | Adjusted p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fast | 85/111 | 76.6% | 0 | 13 | 9 | 0.52347 | 1 |
| Balanced | 90/111 | 81.1% | 0 | 15 | 6 | 0.078354 | 0.23506 |
| Enhanced Thinking | 109/111 | 98.2% | 1 | 29 | 1 | 5.7742e-08 | 1.7323e-07 |

Enhanced Thinking outcomes include 43 direct correct, 1 failed, 21 fixed, 45 kept correct, 1 regressed.

## Streaming completions · original

762 timed requests per configuration. Rates are median output tokens/s. Changes compare Mist with the faster vLLM median at each load. Ranges cover paired trials against that same configuration.

| Clients | mist | vllm | vllm-mtp | basalt | Change | Paired range |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 295.5 | 162.2 | 356.9 | 543.0 | -17.2% | -18.7% to -16.2% |
| 2 | 452.5 | 287.0 | 607.5 | 867.0 | -25.5% | -30.2% to -22.2% |
| 4 | 724.1 | 530.6 | 1,035.3 | 1,251.6 | -30.1% | -30.2% to -30.0% |
| 8 | 1,048.7 | 912.7 | 1,322.2 | 1,769.8 | -20.7% | -23.3% to -18.9% |
| 16 | 2,106.3 | 1,592.5 | 1,358.8 | 2,503.4 | +32.3% | +27.4% to +33.4% |
| 32 | 3,386.9 | 2,636.8 | 1,406.9 | 3,088.0 | +28.4% | +27.5% to +28.5% |
| 64 | 4,839.1 | 3,068.5 | 1,402.8 | 3,180.1 | +57.7% | +57.1% to +58.7% |

| Server | Clients | Median ms | Median first text ms | p95 ms |
| --- | ---: | ---: | ---: | ---: |
| mist | 1 | 426.4 | 41.4 | 451.6 |
| mist | 2 | 563.9 | 48.9 | 583.0 |
| mist | 4 | 693.8 | 51.3 | 770.9 |
| mist | 8 | 950.6 | 61.5 | 1,047.8 |
| mist | 16 | 910.8 | 75.4 | 1,070.4 |
| mist | 32 | 1,132.5 | 95.0 | 1,306.2 |
| mist | 64 | 1,577.2 | 126.6 | 1,893.9 |
| vllm | 1 | 789.3 | 32.7 | 801.9 |
| vllm | 2 | 889.7 | 41.9 | 897.2 |
| vllm | 4 | 965.5 | 76.6 | 970.9 |
| vllm | 8 | 1,123.3 | 75.9 | 1,130.6 |
| vllm | 16 | 1,295.0 | 81.1 | 1,303.2 |
| vllm | 32 | 1,545.3 | 94.0 | 1,590.6 |
| vllm | 64 | 1,863.5 | 155.4 | 3,627.1 |
| vllm-mtp | 1 | 346.0 | 35.0 | 381.9 |
| vllm-mtp | 2 | 411.8 | 37.2 | 455.4 |
| vllm-mtp | 4 | 479.2 | 46.8 | 552.5 |
| vllm-mtp | 8 | 558.9 | 58.7 | 1,024.6 |
| vllm-mtp | 16 | 1,197.1 | 690.5 | 1,613.6 |
| vllm-mtp | 32 | 2,711.8 | 2,212.6 | 3,064.3 |
| vllm-mtp | 64 | 5,508.8 | 5,008.7 | 5,901.0 |
| basalt | 1 | 231.7 | 73.5 | 263.3 |
| basalt | 2 | 294.5 | 78.1 | 326.2 |
| basalt | 4 | 384.1 | 110.7 | 449.6 |
| basalt | 8 | 534.9 | 148.4 | 675.8 |
| basalt | 16 | 789.2 | 288.0 | 899.5 |
| basalt | 32 | 1,281.8 | 533.4 | 1,436.1 |
| basalt | 64 | 2,506.5 | 1,101.3 | 2,829.3 |

## Streaming completions · repeat

2,736 timed requests per configuration. Rates are median output tokens/s. Changes compare Mist with the faster vLLM median at each load. Ranges cover paired trials against that same configuration.

| Clients | mist | vllm | vllm-mtp | Change | Paired range |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 295.5 | 163.2 | 385.8 | -23.4% | -27.1% to -19.2% |
| 2 | 467.6 | 283.5 | 623.9 | -25.1% | -27.4% to -23.4% |
| 4 | 732.3 | 523.2 | 1,056.9 | -30.7% | -32.8% to -29.1% |
| 8 | 1,052.1 | 912.3 | 1,334.0 | -21.1% | -24.2% to -17.5% |
| 16 | 2,112.7 | 1,594.6 | 1,348.3 | +32.5% | +30.6% to +34.1% |
| 32 | 3,406.3 | 2,665.3 | 1,400.6 | +27.8% | +24.6% to +30.9% |
| 44 | 3,948.7 | 3,099.6 | 1,412.4 | +27.4% | +24.5% to +31.3% |
| 64 | 4,820.7 | 3,030.5 | 1,411.8 | +59.1% | +56.8% to +61.6% |

- mist and vllm produced byte-identical text for 94/2736 requests.
- mist and vllm-mtp produced byte-identical text for 83/2736 requests.
- vllm and vllm-mtp produced byte-identical text for 79/2736 requests.

| Server | Clients | Median ms | Median first text ms | p95 ms |
| --- | ---: | ---: | ---: | ---: |
| mist | 1 | 425.1 | 41.2 | 484.8 |
| mist | 2 | 539.9 | 43.3 | 592.6 |
| mist | 4 | 681.7 | 50.7 | 758.4 |
| mist | 8 | 940.1 | 61.5 | 1,044.2 |
| mist | 16 | 927.2 | 78.8 | 1,042.2 |
| mist | 32 | 1,127.2 | 100.3 | 1,318.8 |
| mist | 44 | 1,352.7 | 110.7 | 1,602.3 |
| mist | 64 | 1,584.3 | 126.2 | 1,932.2 |
| vllm | 1 | 783.9 | 19.8 | 791.0 |
| vllm | 2 | 902.2 | 39.0 | 910.5 |
| vllm | 4 | 978.8 | 76.0 | 984.0 |
| vllm | 8 | 1,122.0 | 76.6 | 1,132.4 |
| vllm | 16 | 1,286.3 | 79.7 | 1,306.3 |
| vllm | 32 | 1,524.9 | 100.1 | 1,583.0 |
| vllm | 44 | 1,808.6 | 148.7 | 1,849.7 |
| vllm | 64 | 1,893.1 | 157.0 | 3,688.3 |
| vllm-mtp | 1 | 339.8 | 27.3 | 363.5 |
| vllm-mtp | 2 | 403.7 | 31.0 | 434.2 |
| vllm-mtp | 4 | 468.8 | 47.8 | 510.1 |
| vllm-mtp | 8 | 560.1 | 72.8 | 1,000.0 |
| vllm-mtp | 16 | 1,205.9 | 703.7 | 1,612.1 |
| vllm-mtp | 32 | 2,694.6 | 2,207.3 | 3,094.7 |
| vllm-mtp | 44 | 3,737.2 | 3,241.8 | 4,123.6 |
| vllm-mtp | 64 | 5,527.0 | 5,018.0 | 5,883.2 |

## Mist runtime check

| Start | 1 client | 8 clients | 32 clients | 64 clients | Matched texts |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1-native | 295.3 | 1,050.8 | 3,396.0 | 4,851.7 | 630/630 |
| 2-container | 295.4 | 1,054.1 | 3,403.3 | 4,844.2 | 630/630 |
| 3-container | 295.2 | 1,051.6 | 3,391.9 | 4,850.3 | 630/630 |
| 4-native | 295.2 | 1,052.3 | 3,365.9 | 4,865.6 | 630/630 |
