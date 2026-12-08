"""Bounded same-source transport recovery, not scientific substitution."""
import pytest
import requests
from epw_climate_analyzer import climate_sources as c
URL="https://climate.onebuilding.org/fixture.zip"

@pytest.mark.parametrize("error",[requests.exceptions.Timeout("timeout"),
    requests.exceptions.ConnectionError("reset"),requests.exceptions.ChunkedEncodingError("truncated")])
def test_single_retry_same_url(monkeypatch,error):
    calls=[]
    def download(url,timeout_s):
        calls.append((url,timeout_s))
        if len(calls)==1:raise error
        return b"fixture","application/zip",url
    monkeypatch.setattr(c,"_download_limited",download)
    monkeypatch.setattr("time.sleep",lambda n:None)
    assert c._download_with_transient_retry(URL,10)==(b"fixture","application/zip",URL)
    assert calls==[(URL,10),(URL,10)]

@pytest.mark.parametrize("status",[404,403,429,503])
def test_http_retry_classification(monkeypatch,status):
    response=requests.Response();response.status_code=status
    calls=[]
    def download(*args,**kwargs):
        calls.append(1)
        raise requests.exceptions.HTTPError("source error",response=response)
    monkeypatch.setattr(c,"_download_limited",download)
    monkeypatch.setattr("time.sleep",lambda n:None)
    with pytest.raises(requests.exceptions.HTTPError):c._download_with_transient_retry(URL,10)
    assert len(calls)==(2 if status in (429,503) else 1)

@pytest.mark.parametrize("error",[ValueError("size or identity refused"),requests.exceptions.SSLError("certificate")])
def test_safety_refusal_not_retried(monkeypatch,error):
    calls=[]
    def download(*args,**kwargs):calls.append(1);raise error
    monkeypatch.setattr(c,"_download_limited",download)
    with pytest.raises(type(error)):c._download_with_transient_retry(URL,10)
    assert len(calls)==1
