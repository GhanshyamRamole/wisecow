#!/usr/bin/env python3
"""
Application Health Checker Script
Checks HTTP status codes to determine if an application is up or down.
Supports multiple endpoints, custom headers, and various authentication methods.
"""

import argparse
import sys
import time
import logging
import json
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from urllib.parse import urljoin
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


@dataclass
class HealthCheckResult:
    url: str
    status: str  # UP, DOWN, DEGRADED
    status_code: Optional[int]
    response_time_ms: Optional[float]
    timestamp: str
    error: Optional[str] = None
    expected_status: Optional[int] = None
    content_check: Optional[bool] = None


class ApplicationHealthChecker:
    def __init__(
        self,
        timeout: int = 10,
        retries: int = 3,
        backoff_factor: float = 0.5,
        log_file: str = "app_health.log",
        verbose: bool = False,
    ):
        self.timeout = timeout
        self.retries = retries
        self.backoff_factor = backoff_factor
        self.verbose = verbose

        log_level = logging.DEBUG if verbose else logging.INFO
        logging.basicConfig(
            level=log_level,
            format="%(asctime)s - %(levelname)s - %(message)s",
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler(sys.stdout),
            ],
        )
        self.logger = logging.getLogger(__name__)

        self.session = self._create_session()

    def _create_session(self) -> requests.Session:
        session = requests.Session()
        retry_strategy = Retry(
            total=self.retries,
            backoff_factor=self.backoff_factor,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "OPTIONS"],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        return session

    def check_endpoint(
        self,
        url: str,
        method: str = "GET",
        expected_status: int = 200,
        headers: Optional[Dict[str, str]] = None,
        auth: Optional[tuple] = None,
        content_contains: Optional[str] = None,
        content_not_contains: Optional[str] = None,
        json_path: Optional[str] = None,
        allow_redirects: bool = True,
        verify_ssl: bool = True,
    ) -> HealthCheckResult:
        start_time = time.time()
        timestamp = datetime.utcnow().isoformat() + "Z"

        try:
            response = self.session.request(
                method=method.upper(),
                url=url,
                headers=headers,
                auth=auth,
                timeout=self.timeout,
                allow_redirects=allow_redirects,
                verify=verify_ssl,
            )
            response_time_ms = (time.time() - start_time) * 1000

            status_code = response.status_code
            content_check = None

            if content_contains:
                content_check = content_contains in response.text
            elif content_not_contains:
                content_check = content_not_contains not in response.text
            elif json_path:
                try:
                    data = response.json()
                    keys = json_path.split(".")
                    for key in keys:
                        data = data[key]
                    content_check = True
                except (KeyError, TypeError, ValueError):
                    content_check = False

            if status_code == expected_status and (content_check is None or content_check):
                status = "UP"
            elif 200 <= status_code < 400:
                status = "DEGRADED"
            else:
                status = "DOWN"

            error = None
            if status == "DOWN":
                error = f"Expected status {expected_status}, got {status_code}"
            elif status == "DEGRADED":
                error = f"Unexpected status {status_code} (expected {expected_status})"

            if self.verbose:
                self.logger.debug(f"Response: {status_code} - {response_time_ms:.2f}ms")

            return HealthCheckResult(
                url=url,
                status=status,
                status_code=status_code,
                response_time_ms=round(response_time_ms, 2),
                timestamp=timestamp,
                error=error,
                expected_status=expected_status,
                content_check=content_check,
            )

        except requests.exceptions.Timeout:
            return HealthCheckResult(
                url=url,
                status="DOWN",
                status_code=None,
                response_time_ms=None,
                timestamp=timestamp,
                error=f"Request timeout after {self.timeout}s",
                expected_status=expected_status,
            )
        except requests.exceptions.ConnectionError as e:
            return HealthCheckResult(
                url=url,
                status="DOWN",
                status_code=None,
                response_time_ms=None,
                timestamp=timestamp,
                error=f"Connection error: {str(e)}",
                expected_status=expected_status,
            )
        except requests.exceptions.RequestException as e:
            return HealthCheckResult(
                url=url,
                status="DOWN",
                status_code=None,
                response_time_ms=None,
                timestamp=timestamp,
                error=f"Request error: {str(e)}",
                expected_status=expected_status,
            )

    def check_multiple(
        self,
        endpoints: List[Dict[str, Any]],
    ) -> List[HealthCheckResult]:
        results = []
        for endpoint in endpoints:
            url = endpoint.get("url")
            if not url:
                self.logger.warning("Skipping endpoint with no URL")
                continue

            result = self.check_endpoint(
                url=url,
                method=endpoint.get("method", "GET"),
                expected_status=endpoint.get("expected_status", 200),
                headers=endpoint.get("headers"),
                auth=tuple(endpoint["auth"]) if endpoint.get("auth") else None,
                content_contains=endpoint.get("content_contains"),
                content_not_contains=endpoint.get("content_not_contains"),
                json_path=endpoint.get("json_path"),
                allow_redirects=endpoint.get("allow_redirects", True),
                verify_ssl=endpoint.get("verify_ssl", True),
            )
            results.append(result)
            self._log_result(result)
        return results

    def _log_result(self, result: HealthCheckResult):
        msg = (
            f"{result.url} - {result.status} "
            f"(Status: {result.status_code}, "
            f"Response: {result.response_time_ms}ms)"
        )
        if result.error:
            msg += f" - {result.error}"

        if result.status == "UP":
            self.logger.info(msg)
        elif result.status == "DEGRADED":
            self.logger.warning(msg)
        else:
            self.logger.error(msg)

    def print_summary(self, results: List[HealthCheckResult]):
        print("\n" + "=" * 70)
        print("APPLICATION HEALTH CHECK SUMMARY")
        print("=" * 70)
        print(f"{'URL':<50} {'STATUS':<10} {'CODE':<6} {'TIME(ms)':<10}")
        print("-" * 70)

        up_count = 0
        degraded_count = 0
        down_count = 0

        for result in results:
            status_display = {
                "UP": "\033[92mUP\033[0m",
                "DEGRADED": "\033[93mDEGRADED\033[0m",
                "DOWN": "\033[91mDOWN\033[0m",
            }.get(result.status, result.status)

            code = str(result.status_code) if result.status_code else "N/A"
            time_ms = f"{result.response_time_ms:.2f}" if result.response_time_ms else "N/A"

            print(f"{result.url:<50} {status_display:<20} {code:<6} {time_ms:<10}")

            if result.status == "UP":
                up_count += 1
            elif result.status == "DEGRADED":
                degraded_count += 1
            else:
                down_count += 1

        print("-" * 70)
        print(f"Total: {len(results)} | UP: {up_count} | DEGRADED: {degraded_count} | DOWN: {down_count}")
        print("=" * 70)

    def export_json(self, results: List[HealthCheckResult], filepath: str):
        data = [asdict(r) for r in results]
        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)
        self.logger.info(f"Results exported to {filepath}")


def load_endpoints_from_file(filepath: str) -> List[Dict[str, Any]]:
    with open(filepath, "r") as f:
        if filepath.endswith(".json"):
            return json.load(f)
        elif filepath.endswith((".yaml", ".yml")):
            import yaml
            return yaml.safe_load(f)
        else:
            raise ValueError("Unsupported file format. Use JSON or YAML.")


def main():
    parser = argparse.ArgumentParser(description="Application Health Checker")
    parser.add_argument("urls", nargs="*", help="URLs to check")
    parser.add_argument(
        "-f", "--file", help="JSON/YAML file with endpoint configurations"
    )
    parser.add_argument(
        "-m", "--method", default="GET", help="HTTP method (default: GET)"
    )
    parser.add_argument(
        "-s", "--status", type=int, default=200, help="Expected status code (default: 200)"
    )
    parser.add_argument(
        "-H", "--header", action="append", help="Header in format 'Key: Value'"
    )
    parser.add_argument(
        "--auth", help="Basic auth in format 'user:pass'"
    )
    parser.add_argument(
        "--content-contains", help="String that must be in response body"
    )
    parser.add_argument(
        "--content-not-contains", help="String that must NOT be in response body"
    )
    parser.add_argument(
        "--json-path", help="JSON path to check (e.g., 'status.healthy')"
    )
    parser.add_argument(
        "--no-redirects", action="store_true", help="Don't follow redirects"
    )
    parser.add_argument(
        "--no-verify-ssl", action="store_true", help="Disable SSL verification"
    )
    parser.add_argument(
        "-t", "--timeout", type=int, default=10, help="Request timeout in seconds"
    )
    parser.add_argument(
        "-r", "--retries", type=int, default=3, help="Number of retries"
    )
    parser.add_argument(
        "--log-file", default="app_health.log", help="Log file path"
    )
    parser.add_argument(
        "--export-json", help="Export results to JSON file"
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Verbose output"
    )

    args = parser.parse_args()

    endpoints = []

    if args.file:
        endpoints = load_endpoints_from_file(args.file)
    elif args.urls:
        for url in args.urls:
            headers = {}
            if args.header:
                for h in args.header:
                    if ":" in h:
                        key, value = h.split(":", 1)
                        headers[key.strip()] = value.strip()

            auth = None
            if args.auth:
                user, _, passwd = args.auth.partition(":")
                auth = (user, passwd)

            endpoints.append({
                "url": url,
                "method": args.method,
                "expected_status": args.status,
                "headers": headers if headers else None,
                "auth": auth,
                "content_contains": args.content_contains,
                "content_not_contains": args.content_not_contains,
                "json_path": args.json_path,
                "allow_redirects": not args.no_redirects,
                "verify_ssl": not args.no_verify_ssl,
            })
    else:
        parser.error("Provide URLs or use --file to specify endpoints")

    checker = ApplicationHealthChecker(
        timeout=args.timeout,
        retries=args.retries,
        log_file=args.log_file,
        verbose=args.verbose,
    )

    results = checker.check_multiple(endpoints)
    checker.print_summary(results)

    if args.export_json:
        checker.export_json(results, args.export_json)

    down_count = sum(1 for r in results if r.status == "DOWN")
    sys.exit(1 if down_count > 0 else 0)


if __name__ == "__main__":
    main()