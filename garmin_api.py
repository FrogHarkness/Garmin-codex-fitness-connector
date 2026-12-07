"""Read the documented Garmin Connect Personal API on behalf of one user."""

from __future__ import annotations

import base64
import binascii
import json
import math
import re
import threading
import time
from datetime import date
from pathlib import Path
from urllib.parse import quote

import httpx

SOURCE = "Garmin Connect Personal API"
HOSTS = {
    "global": "https://personal.connectapi.garmin.com",
    "cn": "https://personal.connectapi.garmin.cn",
}
DATE_RANGES = (("startDate", "endDate"), ("fromDate", "toDate"), ("fromDate", "untilDate"))
TOKEN_PATH = "/personalapitoken-service/personal-api/personal-api-key/token"
DATASETS = json.loads(Path(__file__).with_name("endpoints.json").read_text(encoding="utf-8"))


class GarminError(Exception):
    """An error that is safe to show without disclosing credentials or response data."""


def parse_date(value: str) -> date:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise GarminError("Dates must be written as YYYY-MM-DD.")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise GarminError("Invalid calendar date. Use YYYY-MM-DD.") from None


def _param_value(name: str, value: object, spec: dict) -> str:
    kind = spec["type"]
    if kind == "integer" and type(value) is int:
        rendered = str(value)
    elif kind == "number" and (type(value) is int or type(value) is float and math.isfinite(value)):
        rendered = str(value)
    elif kind == "boolean" and type(value) is bool:
        rendered = "true" if value else "false"
    elif kind == "string" and isinstance(value, str) and value.strip():
        rendered = value
    else:
        raise GarminError(f"{name} must be a {kind}.")
    if spec.get("format") == "date":
        parse_date(rendered)
    if "enum" in spec and value not in spec["enum"]:
        raise GarminError(f"{name} must be one of {spec['enum']}.")
    if "minimum" in spec and value < spec["minimum"]:
        raise GarminError(f"{name} must be at least {spec['minimum']}.")
    if "maximum" in spec and value > spec["maximum"]:
        raise GarminError(f"{name} must be at most {spec['maximum']}.")
    return rendered


def request_parts(dataset: str, parameters: dict | None = None) -> tuple[str, list, bool]:
    spec = DATASETS.get(dataset)
    if spec is None:
        raise GarminError("Unknown dataset. Run garmin_datasets for available names.")
    parameters = {} if parameters is None else parameters
    declared = spec["parameters"]
    if extra := parameters.keys() - declared.keys():
        raise GarminError(f"Unsupported parameters for {dataset}: {', '.join(sorted(extra))}.")
    path, query = spec["path"], []
    for name, field in declared.items():
        if name not in parameters:
            if field["required"]:
                raise GarminError(f"{dataset} requires {name}.")
            continue
        value = parameters[name]
        if field["type"] == "array":
            if not isinstance(value, list) or not value:
                raise GarminError(f"{name} must be a non-empty array.")
            query.extend((name, _param_value(name, item, field["items"])) for item in value)
        else:
            rendered = _param_value(name, value, field)
            if field["location"] == "path":
                path = path.replace("{" + name + "}", quote(rendered, safe=""))
            else:
                query.append((name, rendered))
    for start_name, end_name in DATE_RANGES:
        if start_name in parameters and end_name in parameters:
            days = (parse_date(parameters[end_name]) - parse_date(parameters[start_name])).days + 1
            if days < 1:
                raise GarminError(f"{end_name} must be on or after {start_name}.")
            if (limit := spec.get("max_days")) and days > limit:
                raise GarminError(
                    f"{dataset} takes at most {limit} days per request. "
                    "Use garmin_export_history for longer ranges."
                )
    return path, query, spec.get("binary", False)


class GarminAPI:
    def __init__(self, region: str = "global", *, read_key, transport=None):
        if region not in HOSTS:
            raise GarminError("GARMIN_PERSONAL_REGION must be global or cn.")
        self.client = httpx.Client(
            base_url=HOSTS[region], timeout=25, trust_env=False,
            follow_redirects=False, transport=transport,
            headers={"Accept": "*/*"},
        )
        self.read_key = read_key
        self._token = ""
        self._expiry = 0.0
        self._lock = threading.Lock()

    def _request(self, method: str, path: str, authorization: str, **kwargs) -> httpx.Response:
        try:
            return self.client.request(method, path, headers={"Authorization": authorization}, **kwargs)
        except httpx.RequestError:
            raise GarminError("Could not reach the Garmin API over HTTPS. Try again later.") from None

    @staticmethod
    def _check_response(response: httpx.Response, *, token_request: bool = False) -> None:
        status = response.status_code
        if 200 <= status < 300:
            return
        if status == 401:
            message = "Review whether your Garmin Personal API key is valid or expired."
        elif status == 403:
            message = "Garmin denied access. Check the key and the account's server region."
        elif status == 404:
            message = "Garmin did not find this record or endpoint."
        elif status == 429:
            retry_at = response.headers.get("retry-after", "")
            detail = f" Waiting at least {retry_at} seconds is recommended by Garmin." if retry_at.isdecimal() else ""
            message = "Garmin is rate limiting requests. Retry later." + detail
        elif status == 400:
            message = "Garmin rejected these parameters. Check the dataset and try a smaller date range."
        elif status >= 500:
            message = "Garmin returned a server error. Try again later."
        else:
            message = "Garmin returned an unexpected HTTP response."
        stage = "token exchange" if token_request else "data request"
        raise GarminError(f"Garmin {stage} returned HTTP {status}. {message}")

    def _access_token(self, *, rejected: str | None = None) -> str:
        with self._lock:
            if self._token and self._token != rejected and time.time() < self._expiry - 60:
                return self._token
            response = self._request("POST", TOKEN_PATH, "ApiKey " + self.read_key())
            self._check_response(response, token_request=True)
            token = response.text.strip()
            try:
                if not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", token):
                    raise ValueError
                payload = token.split(".")[1]
                decoded = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
                expiry = json.loads(decoded)["exp"]
                if type(expiry) not in (int, float) or not math.isfinite(expiry) or expiry <= time.time():
                    raise ValueError
            except (ValueError, KeyError, TypeError, OverflowError, binascii.Error):
                raise GarminError("Garmin did not return a valid active access token.") from None
            # The expiry is a cache hint only. Garmin validates the token on each request.
            self._token = token
            self._expiry = expiry
            return token

    def read(self, dataset: str, parameters: dict | None = None):
        path, query, binary = request_parts(dataset, parameters)
        token = self._access_token()
        response = self._request("GET", path, "Bearer " + token, params=query)
        if response.status_code == 401:
            token = self._access_token(rejected=token)
            response = self._request("GET", path, "Bearer " + token, params=query)
        self._check_response(response)
        if binary:
            if not response.content.startswith((b"PK\x03\x04", b"PK\x05\x06")):
                raise GarminError("Garmin did not return an activity ZIP.")
            return response.content
        if response.status_code == 204 or not response.content.strip():
            return None
        try:
            return response.json()
        except ValueError:
            raise GarminError("Garmin did not return valid JSON for this dataset.") from None
