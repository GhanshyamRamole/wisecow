#!/usr/bin/env python3
"""
System Health Monitoring Script
Monitors CPU usage, memory usage, disk space, and running processes.
Alerts when metrics exceed predefined thresholds.
"""

import psutil
import time
import logging
import argparse
import sys
from datetime import datetime
from typing import Dict, Any


class SystemHealthMonitor:
    def __init__(
        self,
        cpu_threshold: float = 80.0,
        memory_threshold: float = 80.0,
        disk_threshold: float = 80.0,
        process_threshold: int = 300,
        log_file: str = "system_health.log",
        interval: int = 60,
    ):
        self.cpu_threshold = cpu_threshold
        self.memory_threshold = memory_threshold
        self.disk_threshold = disk_threshold
        self.process_threshold = process_threshold
        self.interval = interval

        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s - %(levelname)s - %(message)s",
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler(sys.stdout),
            ],
        )
        self.logger = logging.getLogger(__name__)

    def check_cpu(self) -> Dict[str, Any]:
        cpu_percent = psutil.cpu_percent(interval=1)
        status = "OK" if cpu_percent < self.cpu_threshold else "ALERT"
        return {
            "metric": "CPU Usage",
            "value": cpu_percent,
            "unit": "%",
            "threshold": self.cpu_threshold,
            "status": status,
        }

    def check_memory(self) -> Dict[str, Any]:
        memory = psutil.virtual_memory()
        memory_percent = memory.percent
        status = "OK" if memory_percent < self.memory_threshold else "ALERT"
        return {
            "metric": "Memory Usage",
            "value": memory_percent,
            "unit": "%",
            "threshold": self.memory_threshold,
            "status": status,
        }

    def check_disk(self, path: str = "/") -> Dict[str, Any]:
        disk = psutil.disk_usage(path)
        disk_percent = (disk.used / disk.total) * 100
        status = "OK" if disk_percent < self.disk_threshold else "ALERT"
        return {
            "metric": f"Disk Usage ({path})",
            "value": round(disk_percent, 2),
            "unit": "%",
            "threshold": self.disk_threshold,
            "status": status,
        }

    def check_processes(self) -> Dict[str, Any]:
        process_count = len(psutil.pids())
        status = "OK" if process_count < self.process_threshold else "ALERT"
        return {
            "metric": "Running Processes",
            "value": process_count,
            "unit": "count",
            "threshold": self.process_threshold,
            "status": status,
        }

    def check_load_average(self) -> Dict[str, Any]:
        load1, load5, load15 = psutil.getloadavg()
        cpu_count = psutil.cpu_count()
        load_percent = (load1 / cpu_count) * 100
        status = "OK" if load_percent < self.cpu_threshold else "ALERT"
        return {
            "metric": "Load Average (1min)",
            "value": round(load1, 2),
            "unit": "per CPU",
            "threshold": self.cpu_threshold,
            "status": status,
        }

    def run_checks(self) -> list:
        checks = [
            self.check_cpu(),
            self.check_memory(),
            self.check_disk(),
            self.check_processes(),
            self.check_load_average(),
        ]
        return checks

    def log_results(self, checks: list):
        for check in checks:
            msg = (
                f"{check['metric']}: {check['value']}{check['unit']} "
                f"(Threshold: {check['threshold']}{check['unit']}) - {check['status']}"
            )
            if check["status"] == "ALERT":
                self.logger.warning(msg)
            else:
                self.logger.info(msg)

    def run_once(self):
        self.logger.info("=" * 50)
        self.logger.info("System Health Check Started")
        checks = self.run_checks()
        self.log_results(checks)
        self.logger.info("System Health Check Completed")
        self.logger.info("=" * 50)
        return any(c["status"] == "ALERT" for c in checks)

    def run_continuous(self):
        self.logger.info(f"Starting continuous monitoring (interval: {self.interval}s)")
        self.logger.info(
            f"Thresholds - CPU: {self.cpu_threshold}%, "
            f"Memory: {self.memory_threshold}%, "
            f"Disk: {self.disk_threshold}%, "
            f"Processes: {self.process_threshold}"
        )
        try:
            while True:
                self.run_once()
                time.sleep(self.interval)
        except KeyboardInterrupt:
            self.logger.info("Monitoring stopped by user")


def main():
    parser = argparse.ArgumentParser(description="System Health Monitoring Script")
    parser.add_argument(
        "--cpu", type=float, default=80.0, help="CPU usage threshold % (default: 80)"
    )
    parser.add_argument(
        "--memory", type=float, default=80.0, help="Memory usage threshold % (default: 80)"
    )
    parser.add_argument(
        "--disk", type=float, default=80.0, help="Disk usage threshold % (default: 80)"
    )
    parser.add_argument(
        "--processes", type=int, default=300, help="Process count threshold (default: 300)"
    )
    parser.add_argument(
        "--interval", type=int, default=60, help="Check interval in seconds (default: 60)"
    )
    parser.add_argument(
        "--log-file", type=str, default="system_health.log", help="Log file path"
    )
    parser.add_argument(
        "--once", action="store_true", help="Run once and exit"
    )

    args = parser.parse_args()

    monitor = SystemHealthMonitor(
        cpu_threshold=args.cpu,
        memory_threshold=args.memory,
        disk_threshold=args.disk,
        process_threshold=args.processes,
        log_file=args.log_file,
        interval=args.interval,
    )

    if args.once:
        has_alert = monitor.run_once()
        sys.exit(1 if has_alert else 0)
    else:
        monitor.run_continuous()


if __name__ == "__main__":
    main()