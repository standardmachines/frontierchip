from __future__ import annotations

import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

from frontierchip import __version__
from frontierchip.artifacts import FileDigest, iter_file_chunks
from frontierchip.contract import (
    API_PREFIX,
    CURRENT_RELEASE,
    RELEASE_API_URLS,
    RELEASE_HEADER,
    SUBMISSION_TERMINAL_STATUSES,
    minor_version,
    release_spec,
)

# Longer than the longest grading limit, 72,000 s, plus time in the queue and to start a machine.
DEFAULT_WAIT_SECONDS = 79_200.0
_RETRYABLE_STATUS_CODES = frozenset({429, 502, 503, 504})
_NON_IDEMPOTENT_RETRYABLE_STATUS_CODES = frozenset({429, 503})
_LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


def _validate_url_security(
    url: str,
    *,
    allow_insecure_http: bool,
    has_custom_transport: bool,
    label: str,
) -> None:
    parsed = urlparse(url)
    if parsed.scheme == "https":
        return
    if parsed.scheme == "http":
        if allow_insecure_http or parsed.hostname in _LOOPBACK_HOSTS:
            return
        if has_custom_transport and parsed.hostname == "testserver":
            return
        raise ApiError(
            f"refusing cleartext http:// for {label} ({url}); "
            "https:// is required for non-loopback URLs",
            code="INSECURE_URL",
        )
    raise ApiError(f"unsupported URL scheme for {label}: {parsed.scheme!r}", code="INVALID_URL")


class ApiError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        code: str = "API_ERROR",
        retry_after_seconds: int | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.retry_after_seconds = retry_after_seconds


def resolve_api_url(explicit: str | None = None, release: str = CURRENT_RELEASE) -> str:
    """Return the explicit URL, then FC_API_URL, then the grader for ``release``."""
    given = explicit or os.environ.get("FC_API_URL")
    raw = (given or RELEASE_API_URLS[minor_version(release) or ""]).strip()
    return raw.rstrip("/")


def resolve_api_key(explicit: str | None = None) -> str | None:
    raw = explicit if explicit is not None else os.environ.get("FC_API_KEY")
    if raw is None:
        return None
    cleaned = raw.strip()
    return cleaned or None


def _parse_error_response(response: httpx.Response) -> ApiError:
    retry_after: int | None = None
    header_retry = response.headers.get("Retry-After")
    if header_retry and header_retry.isdigit():
        retry_after = int(header_retry)
    code = f"HTTP_{response.status_code}"
    message = f"HTTP {response.status_code}"
    try:
        body = response.json()
    except ValueError:
        body = None
    if isinstance(body, dict) and isinstance(body.get("error"), dict):
        err = body["error"]
        if isinstance(err.get("code"), str):
            code = err["code"]
        if isinstance(err.get("message"), str):
            message = err["message"]
        if isinstance(err.get("retry_after_seconds"), int):
            retry_after = err["retry_after_seconds"]
    return ApiError(
        message,
        status_code=response.status_code,
        code=code,
        retry_after_seconds=retry_after,
    )


class HostedGradingClient:
    def __init__(
        self,
        *,
        base_url: str | None = None,
        release: str = CURRENT_RELEASE,
        api_key: str | None = None,
        timeout_sec: float = 60.0,
        max_retries: int = 5,
        backoff_base_sec: float = 0.5,
        allow_insecure_http: bool = False,
        transport: httpx.BaseTransport | None = None,
        upload_transport: httpx.BaseTransport | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.release = release
        self.base_url = resolve_api_url(base_url, release)
        self.allow_insecure_http = allow_insecure_http
        self._has_custom_transport = transport is not None
        self._has_custom_upload_transport = upload_transport is not None or transport is not None
        _validate_url_security(
            self.base_url,
            allow_insecure_http=allow_insecure_http,
            has_custom_transport=self._has_custom_transport,
            label="API base URL",
        )
        self.api_key = resolve_api_key(api_key)
        self.timeout_sec = timeout_sec
        self.max_retries = max_retries
        self.backoff_base_sec = backoff_base_sec
        self._sleep = sleep_fn
        self._api_client = httpx.Client(
            base_url=self.base_url,
            timeout=timeout_sec,
            transport=transport,
            follow_redirects=False,
            headers={"User-Agent": f"frontierchip/{__version__}"},
        )
        self._upload_client = httpx.Client(
            timeout=max(timeout_sec, 300.0),
            transport=upload_transport if upload_transport is not None else transport,
            follow_redirects=False,
        )

    def close(self) -> None:
        self._api_client.close()
        self._upload_client.close()

    def __enter__(self) -> HostedGradingClient:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def _auth_headers(self) -> dict[str, str]:
        if not self.api_key:
            raise ApiError(
                "FC_API_KEY is not set; export FC_API_KEY or pass --api-key",
                status_code=401,
                code="MISSING_API_KEY",
            )
        return {"Authorization": f"Bearer {self.api_key}"}

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        auth: bool = True,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        idempotent: bool | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        headers = {**(self._auth_headers() if auth else {}), **(extra_headers or {})}
        is_idempotent = (
            idempotent if idempotent is not None else method.upper() in ("GET", "HEAD", "PUT")
        )
        retry_statuses = (
            _RETRYABLE_STATUS_CODES if is_idempotent else _NON_IDEMPOTENT_RETRYABLE_STATUS_CODES
        )
        last_error: ApiError | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self._api_client.request(
                    method,
                    path,
                    headers=headers,
                    json=json_body,
                    params=params,
                )
            except httpx.TransportError as exc:
                last_error = ApiError(
                    f"network error calling {method} {path}: {exc}", code="NETWORK_ERROR"
                )
                if is_idempotent and attempt < self.max_retries:
                    self._sleep(self.backoff_base_sec * (2**attempt))
                    continue
                raise last_error from exc

            if 200 <= response.status_code < 300:
                try:
                    data = response.json()
                except ValueError as exc:
                    raise ApiError(
                        f"non-JSON response from {method} {path}",
                        status_code=response.status_code,
                        code="INVALID_RESPONSE",
                    ) from exc
                if not isinstance(data, dict):
                    raise ApiError(
                        f"unexpected JSON payload from {method} {path}",
                        status_code=response.status_code,
                        code="INVALID_RESPONSE",
                    )
                return data

            err = _parse_error_response(response)
            last_error = err
            if response.status_code in retry_statuses and attempt < self.max_retries:
                delay = (
                    float(err.retry_after_seconds)
                    if err.retry_after_seconds is not None and err.retry_after_seconds > 0
                    else self.backoff_base_sec * (2**attempt)
                )
                self._sleep(min(delay, 60.0))
                continue
            raise err

        assert last_error is not None
        raise last_error

    def health(self) -> dict[str, Any]:
        return self._request_json("GET", f"{API_PREFIX}/health", auth=False)

    def meta(self) -> dict[str, Any]:
        return self._request_json("GET", f"{API_PREFIX}/meta", auth=False)

    def whoami(self) -> dict[str, Any]:
        return self._request_json("GET", f"{API_PREFIX}/auth/whoami", auth=True)

    def init_submission(
        self,
        *,
        task_id: str,
        artifact_sha256: str,
        artifact_bytes: int,
        clock_period_ps: int | None = None,
        run_id: str | None = None,
        attempt_id: str | None = None,
        model_label: str | None = None,
        built_for: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "task_id": task_id,
            "artifact_sha256": artifact_sha256,
            "artifact_bytes": artifact_bytes,
            "clock_period_ps": clock_period_ps,
            "run_id": run_id,
            "attempt_id": attempt_id,
            "model_label": model_label,
        }
        return self._request_json(
            "POST",
            f"{API_PREFIX}/submissions/init",
            auth=True,
            json_body=body,
            extra_headers={RELEASE_HEADER: built_for} if built_for else None,
        )

    def upload_artifact(
        self,
        upload_spec: dict[str, Any],
        artifact_path: Path,
        digest: FileDigest,
    ) -> None:
        method = str(upload_spec.get("method", "PUT")).upper()
        url = upload_spec.get("url")
        if method != "PUT" or not isinstance(url, str) or not url:
            raise ApiError(
                "invalid upload descriptor returned by /submissions/init", code="INVALID_UPLOAD"
            )
        if url.startswith("/"):
            url = f"{self.base_url}{url}"
        _validate_url_security(
            url,
            allow_insecure_http=self.allow_insecure_http,
            has_custom_transport=self._has_custom_upload_transport,
            label="presigned upload URL",
        )

        raw_headers = upload_spec.get("headers")
        headers: dict[str, str] = {}
        if isinstance(raw_headers, dict):
            headers = {str(k): str(v) for k, v in raw_headers.items()}
        headers.setdefault("Content-Type", "application/octet-stream")
        headers["Content-Length"] = str(digest.size_bytes)
        if (
            "x-amz-checksum-sha256" in headers
            and headers["x-amz-checksum-sha256"] != digest.sha256_b64
        ):
            raise ApiError(
                "server upload checksum header disagrees with local artifact SHA-256",
                code="CHECKSUM_MISMATCH",
            )
        headers.setdefault("x-amz-checksum-sha256", digest.sha256_b64)

        last_error: ApiError | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self._upload_client.put(
                    url,
                    headers=headers,
                    content=iter_file_chunks(artifact_path),
                )
            except httpx.TransportError as exc:
                last_error = ApiError(f"upload network error: {exc}", code="UPLOAD_NETWORK_ERROR")
                if attempt < self.max_retries:
                    self._sleep(self.backoff_base_sec * (2**attempt))
                    continue
                raise last_error from exc

            if 200 <= response.status_code < 300:
                return
            err = _parse_error_response(response)
            last_error = err
            if response.status_code in _RETRYABLE_STATUS_CODES and attempt < self.max_retries:
                self._sleep(self.backoff_base_sec * (2**attempt))
                continue
            raise err

        assert last_error is not None
        raise last_error

    def finalize_submission(self, submission_id: str) -> dict[str, Any]:
        return self._request_json(
            "POST",
            f"{API_PREFIX}/submissions/{submission_id}/finalize",
            auth=True,
            json_body={},
            idempotent=True,
        )

    def get_submission(self, submission_id: str) -> dict[str, Any]:
        return self._request_json("GET", f"{API_PREFIX}/submissions/{submission_id}", auth=True)

    def poll_submission(
        self,
        submission_id: str,
        *,
        poll_interval_sec: float = 2.0,
        timeout_sec: float = DEFAULT_WAIT_SECONDS,
    ) -> dict[str, Any]:
        deadline = time.monotonic() + timeout_sec
        interval = max(0.05, poll_interval_sec)
        while True:
            result = self.get_submission(submission_id)
            if result.get("status") in SUBMISSION_TERMINAL_STATUSES:
                return result
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                status = result.get("status")
                raise ApiError(
                    f"stopped waiting for submission {submission_id} after {timeout_sec:,.0f} s "
                    f"(last status: {status}). Only the wait ended: grading continues. Run the "
                    "same command again to resume the wait, or `frontierchip status "
                    f"{submission_id}` to check the result.",
                    code="POLL_TIMEOUT",
                )
            self._sleep(min(interval, remaining))

    def create_run(
        self,
        *,
        model_label: str,
        split: str = "public",
        single_attempt_policy: bool | None = None,
        attempts_per_task: int | None = None,
        metadata: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        spec = release_spec(self.release)
        if spec is None:
            raise ApiError(
                f"unsupported or invalid release {self.release!r}",
                code="INVALID_RELEASE",
            )
        default_attempts = spec.attempts_per_task

        if attempts_per_task is not None:
            if (
                isinstance(attempts_per_task, bool)
                or not isinstance(attempts_per_task, int)
                or attempts_per_task < 1
            ):
                raise ApiError(
                    f"attempts_per_task must be a positive integer, got {attempts_per_task!r}",
                    code="INVALID_ATTEMPTS",
                )
            if spec is not None and attempts_per_task != spec.attempts_per_task:
                raise ApiError(
                    f"release {self.release} requires attempts_per_task={spec.attempts_per_task}, "
                    f"got {attempts_per_task}",
                    code="INVALID_ATTEMPTS",
                )
            if single_attempt_policy is not None and single_attempt_policy != (
                attempts_per_task == 1
            ):
                raise ApiError(
                    f"single_attempt_policy={single_attempt_policy} conflicts with "
                    f"attempts_per_task={attempts_per_task}",
                    code="INVALID_POLICY",
                )
            resolved_attempts = attempts_per_task
            resolved_single = attempts_per_task == 1
        elif single_attempt_policy is None:
            resolved_attempts = default_attempts
            resolved_single = default_attempts == 1
        else:
            if spec is not None and spec.attempts_per_task > 1 and single_attempt_policy:
                raise ApiError(
                    f"release {self.release} requires single_attempt_policy=False "
                    f"(k={spec.attempts_per_task})",
                    code="INVALID_POLICY",
                )
            resolved_single = single_attempt_policy
            resolved_attempts = default_attempts

        body: dict[str, Any] = {
            "model_label": model_label,
            "split": split,
            "single_attempt_policy": resolved_single,
            "metadata": metadata or {},
        }
        if resolved_attempts > 1 or attempts_per_task is not None:
            body["attempts_per_task"] = resolved_attempts
        if idempotency_key is not None:
            body["idempotency_key"] = idempotency_key
        return self._request_json(
            "POST",
            f"{API_PREFIX}/runs",
            auth=True,
            json_body=body,
            idempotent=idempotency_key is not None,
        )

    def get_run(self, run_id: str) -> dict[str, Any]:
        return self._request_json("GET", f"{API_PREFIX}/runs/{run_id}", auth=True)

    def issue_run_certificate(self, run_id: str) -> dict[str, Any]:
        return self._request_json(
            "POST",
            f"{API_PREFIX}/runs/{run_id}/certificate",
            auth=True,
            json_body={},
        )
