"""The data download retries a timeout or a dropped connection and raises an HTTP error at once.

The World Bank API timed out once on 30 Nov 2026 and answered at once on the next try, which had stopped the whole
refresh. No network is used here.
"""
import io
import urllib.error
import urllib.request

import pytest

from bk_elnino import sources as S


class Response(io.BytesIO):
    headers = {"Last-Modified": "Tue, 10 Nov 2026 13:53:24 GMT"}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def fake_urlopen(failures: list):
    calls = []

    def urlopen(req, timeout):
        calls.append(req.full_url)
        if len(calls) <= len(failures):
            raise failures[len(calls) - 1]
        return Response(b"data")
    return urlopen, calls


@pytest.mark.parametrize("error", [TimeoutError("The read operation timed out"),
                                   urllib.error.URLError("connection reset")])
def test_download_retries_a_timeout_or_dropped_connection(monkeypatch, error):
    urlopen, calls = fake_urlopen([error])
    monkeypatch.setattr(S.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(S.time, "sleep", lambda seconds: None)
    body, last_modified = S.download(urllib.request.Request("https://api.worldbank.org/v2/x"))
    assert body == b"data" and last_modified.startswith("Tue") and len(calls) == 2


def test_download_gives_up_after_three_tries(monkeypatch):
    urlopen, calls = fake_urlopen([TimeoutError("slow")] * 3)
    monkeypatch.setattr(S.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(S.time, "sleep", lambda seconds: None)
    with pytest.raises(TimeoutError):
        S.download(urllib.request.Request("https://api.worldbank.org/v2/x"))
    assert len(calls) == 3


def test_download_raises_an_http_error_at_once(monkeypatch):
    req = urllib.request.Request("https://www.ncei.noaa.gov/x")
    urlopen, calls = fake_urlopen([urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, None)])
    monkeypatch.setattr(S.urllib.request, "urlopen", urlopen)
    with pytest.raises(urllib.error.HTTPError):
        S.download(req)
    assert len(calls) == 1
