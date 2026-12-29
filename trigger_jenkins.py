#!/usr/bin/env python3
"""Trigger and monitor a Jenkins pipeline build using only Python stdlib.

Configuration precedence (highest to lowest):
  1. CLI flags (--url, --job, --user, --token)
  2. Environment variables (JENKINS_URL, JENKINS_JOB, JENKINS_USER, JENKINS_TOKEN)
  3. Properties file (default: jenkins_vars.properties next to this script)
  4. Built-in defaults (http://localhost:8080, Jenkins_Test)

Examples:
  # After filling in jenkins_vars.properties:
  python3 trigger_jenkins.py

  python3 trigger_jenkins.py --config /path/to/jenkins_vars.properties --no-wait
"""

import argparse
import base64
import getpass
import http.cookiejar
import json
import os
from pathlib import Path
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_PROPERTIES_FILE = Path(__file__).resolve().with_name("jenkins_vars.properties")


def load_properties(path: Path) -> dict[str, str]:
    """Parse a simple Java-style .properties file (KEY=VALUE, # or ! comments)."""
    props: dict[str, str] = {}
    if not path.is_file():
        return props
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("!"):
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key:
            props[key] = value
    return props


def job_api_path(job_name: str) -> str:
    """Convert 'Jenkins_Test' or 'folder/Jenkins_Test' to '/job/.../' URL path."""
    parts = [p for p in job_name.strip("/").split("/") if p]
    if not parts:
        raise ValueError("Job name cannot be empty.")
    return "".join(f"/job/{urllib.parse.quote(part, safe='')}" for part in parts)


class JenkinsClient:
    def __init__(self, base_url: str, user: str = "", token: str = "", timeout: int = 15):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.auth_header = None
        if user or token:
            raw = f"{user}:{token}".encode("utf-8")
            self.auth_header = "Basic " + base64.b64encode(raw).decode("ascii")

        # Cookie jar keeps session cookies paired with Jenkins CSRF crumbs.
        self.cookies = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookies)
        )
        self.crumb_headers = {}

    def _request(self, method: str, url: str, data: bytes | None = None, headers: dict | None = None):
        if not url.startswith("http"):
            url = f"{self.base_url}{url}"
        req_headers = dict(headers or {})
        if self.auth_header:
            req_headers["Authorization"] = self.auth_header
        if method.upper() == "POST":
            req_headers.update(self.crumb_headers)

        req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
        return self.opener.open(req, timeout=self.timeout)

    def fetch_crumb(self) -> None:
        """Fetch CSRF crumb if enabled on the Jenkins server."""
        try:
            with self._request("GET", "/crumbIssuer/api/json") as resp:
                payload = json.loads(resp.read().decode("utf-8"))
                field = payload.get("crumbRequestField")
                crumb = payload.get("crumb")
                if field and crumb:
                    self.crumb_headers = {field: crumb}
        except urllib.error.HTTPError as err:
            # 404 means CSRF protection is disabled.
            if err.code == 404:
                return
            raise

    def verify_job_exists(self, job_name: str) -> dict:
        path = f"{job_api_path(job_name)}/api/json"
        with self._request("GET", path) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def trigger_build(self, job_name: str, params: dict | None = None) -> str:
        """Trigger a build and return the queue item URL."""
        job_path = job_api_path(job_name)
        if params:
            encoded = urllib.parse.urlencode(params).encode("utf-8")
            url = f"{job_path}/buildWithParameters"
            headers = {"Content-Type": "application/x-www-form-urlencoded"}
            with self._request("POST", url, data=encoded, headers=headers) as resp:
                return resp.headers.get("Location", "")

        try:
            with self._request("POST", f"{job_path}/build") as resp:
                return resp.headers.get("Location", "")
        except urllib.error.HTTPError as err:
            # Parameterized jobs reject /build with HTTP 400; retry /buildWithParameters.
            if err.code == 400:
                with self._request("POST", f"{job_path}/buildWithParameters") as resp:
                    return resp.headers.get("Location", "")
            raise

    def wait_for_build_number(self, queue_url: str, poll_interval: float = 1.5, max_wait: int = 120) -> int:
        api_url = queue_url.rstrip("/") + "/api/json"
        deadline = time.monotonic() + max_wait
        while time.monotonic() < deadline:
            with self._request("GET", api_url) as resp:
                item = json.loads(resp.read().decode("utf-8"))
            if item.get("cancelled"):
                raise RuntimeError("Queued build was cancelled in Jenkins.")
            executable = item.get("executable")
            if executable and "number" in executable:
                return int(executable["number"])
            why = item.get("why")
            if why:
                print(f"Waiting in queue: {why}")
            time.sleep(poll_interval)
        raise TimeoutError(f"Timed out waiting for build to leave queue: {queue_url}")

    def stream_console(self, job_name: str, build_number: int, poll_interval: float = 1.5) -> str:
        """Stream console output until the build finishes and return its result."""
        job_path = job_api_path(job_name)
        offset = 0
        more_data = True

        while more_data:
            url = f"{job_path}/{build_number}/logText/progressiveText?start={offset}"
            with self._request("GET", url) as resp:
                chunk = resp.read().decode("utf-8", errors="replace")
                if chunk:
                    print(chunk, end="", flush=True)
                next_size = resp.headers.get("X-Text-Size")
                if next_size is not None:
                    offset = int(next_size)
                more_data = resp.headers.get("X-More-Data", "").lower() == "true"
            if more_data:
                time.sleep(poll_interval)

        # Fetch final build metadata once console output ends.
        build_url = f"{job_path}/{build_number}/api/json"
        for _ in range(10):
            with self._request("GET", build_url) as resp:
                info = json.loads(resp.read().decode("utf-8"))
            if not info.get("building") and info.get("result"):
                return str(info["result"])
            time.sleep(0.5)
        return "UNKNOWN"


def parse_params(raw_params: list[str]) -> dict:
    parsed = {}
    for entry in raw_params:
        if "=" not in entry:
            raise ValueError(f"Invalid --param '{entry}'. Expected KEY=VALUE.")
        key, value = entry.split("=", 1)
        parsed[key.strip()] = value
    return parsed


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Connect to Jenkins and trigger a pipeline build."
    )
    parser.add_argument(
        "--config",
        default=str(DEFAULT_PROPERTIES_FILE),
        help="Path to .properties config file (default: jenkins_vars.properties next to this script)",
    )
    parser.add_argument(
        "--url",
        default=None,
        help="Jenkins base URL (default: JENKINS_URL env/properties or http://localhost:8080)",
    )
    parser.add_argument(
        "--job",
        default=None,
        help="Pipeline job name (default: JENKINS_JOB env/properties or Jenkins_Test)",
    )
    parser.add_argument(
        "--user",
        default=None,
        help="Jenkins username (or set JENKINS_USER in env/properties)",
    )
    parser.add_argument(
        "--token",
        default=None,
        help="Jenkins API token (or set JENKINS_TOKEN in env/properties)",
    )
    parser.add_argument(
        "--param",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="Optional build parameter (may be repeated)",
    )
    parser.add_argument(
        "--no-auth",
        action="store_true",
        help="Connect without authentication (for unsecured local Jenkins)",
    )
    parser.add_argument(
        "--no-wait",
        action="store_true",
        help="Trigger the build and exit without waiting for completion",
    )
    parser.add_argument(
        "--no-console",
        action="store_true",
        help="Wait for completion without streaming full console output",
    )
    args = parser.parse_args()

    config_path = Path(args.config)
    props = load_properties(config_path)

    def resolve(cli_value: str | None, key: str, default: str = "") -> str:
        if cli_value is not None:
            return cli_value
        env_value = os.environ.get(key)
        if env_value:
            return env_value
        return props.get(key, default)

    jenkins_url = resolve(args.url, "JENKINS_URL", "http://localhost:8080")
    jenkins_job = resolve(args.job, "JENKINS_JOB", "Jenkins_Test")

    user = ""
    token = ""
    if not args.no_auth:
        user = resolve(args.user, "JENKINS_USER") or input("Jenkins username: ").strip()
        token = resolve(args.token, "JENKINS_TOKEN") or getpass.getpass("Jenkins API token: ")

    try:
        params = parse_params(args.param)
        client = JenkinsClient(jenkins_url, user=user, token=token)

        print(f"Connecting to {client.base_url} ...")
        client.fetch_crumb()

        job_info = client.verify_job_exists(jenkins_job)
        print(f"Found job: {job_info.get('fullName') or jenkins_job}")

        print(f"Triggering build for '{jenkins_job}' ...")
        queue_url = client.trigger_build(jenkins_job, params=params or None)
        print(f"Build queued: {queue_url or '(no queue Location header returned)'}")

        if args.no_wait:
            return 0

        if not queue_url:
            print("Cannot track build without a queue Location header.", file=sys.stderr)
            return 1

        build_number = client.wait_for_build_number(queue_url)
        build_page = f"{client.base_url}{job_api_path(jenkins_job)}/{build_number}/"
        print(f"Build #{build_number} started: {build_page}\n")

        if args.no_console:
            build_api = f"{job_api_path(jenkins_job)}/{build_number}/api/json"
            while True:
                with client._request("GET", build_api) as resp:
                    info = json.loads(resp.read().decode("utf-8"))
                if not info.get("building") and info.get("result"):
                    result = str(info["result"])
                    break
                time.sleep(1.5)
        else:
            result = client.stream_console(jenkins_job, build_number)

        print(f"\nBuild #{build_number} finished with result: {result}")
        print(f"View details: {build_page}")
        return 0 if result == "SUCCESS" else 1

    except urllib.error.HTTPError as err:
        if err.code in (401, 403):
            print(
                f"Authentication/permission error (HTTP {err.code}). "
                "Check your username, API token, and job Build permission.",
                file=sys.stderr,
            )
        elif err.code == 404:
            print(
                f"Resource not found (HTTP 404). Verify job name '{jenkins_job}' "
                f"and Jenkins URL '{jenkins_url}'.",
                file=sys.stderr,
            )
        else:
            print(f"Jenkins HTTP error {err.code}: {err.reason}", file=sys.stderr)
        return 1
    except urllib.error.URLError as err:
        print(
            f"Could not connect to Jenkins at '{jenkins_url}': {err.reason}",
            file=sys.stderr,
        )
        return 1
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
