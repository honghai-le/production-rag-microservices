"""MetricsSinkPort adapter: CloudWatch Embedded Metric Format. A JSON log line becomes metrics, no API call."""

from __future__ import annotations

import json
import sys
import time


class CloudWatchEmfSink:
    def __init__(self, namespace: str, *, service: str = "ms-validator") -> None:
        self._namespace = namespace
        self._service = service

    async def put(self, metrics: dict[str, float], *, properties: dict[str, str]) -> None:
        record = {
            "_aws": {
                "Timestamp": int(time.time() * 1000),
                "CloudWatchMetrics": [
                    {
                        "Namespace": self._namespace,
                        "Dimensions": [["Service"]],
                        "Metrics": [{"Name": name} for name in metrics],
                    }
                ],
            },
            "Service": self._service,
            **properties,
            **metrics,
        }
        # The awslogs driver ships stdout to CloudWatch Logs, which extracts the metrics.
        sys.stdout.write(json.dumps(record) + "\n")
        sys.stdout.flush()
