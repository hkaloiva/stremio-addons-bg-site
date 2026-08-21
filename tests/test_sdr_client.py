import pytest
import responses

from tournament_pipeline.config import SDRSettings
from tournament_pipeline.sdr_client import SDRAuthError, SDRClient

BASE_URL = "https://sdr.example.test"


def make_client(username="user@example.com", password="secret"):
    settings = SDRSettings(base_url=BASE_URL, username=username, password=password, login_path="/login")
    return SDRClient(settings=settings)


def test_login_missing_credentials_raises():
    client = make_client(username=None, password=None)
    with pytest.raises(SDRAuthError):
        client.login()


@responses.activate
def test_login_success_sets_xsrf_header_and_marks_authenticated():
    responses.add(
        responses.GET,
        f"{BASE_URL}/login",
        body="<html></html>",
        status=200,
        headers={"Set-Cookie": "XSRF-TOKEN=abc%3D123; Path=/"},
    )
    responses.add(
        responses.POST,
        f"{BASE_URL}/login",
        body="",
        status=200,
        headers={"Set-Cookie": "laravel_session=xyz; Path=/"},
    )

    client = make_client()
    client.login()

    assert client._authenticated is True
    assert client.session.headers["X-XSRF-TOKEN"] == "abc=123"


@responses.activate
def test_login_failure_without_session_cookie_raises():
    responses.add(responses.GET, f"{BASE_URL}/login", body="<html></html>", status=200)
    responses.add(responses.POST, f"{BASE_URL}/login", body="", status=200)

    client = make_client()
    with pytest.raises(SDRAuthError):
        client.login()


@responses.activate
def test_iter_external_objects_paginates_until_last_page():
    responses.add(
        responses.GET,
        f"{BASE_URL}/login",
        body="<html></html>",
        status=200,
        headers={"Set-Cookie": "XSRF-TOKEN=tok; Path=/"},
    )
    responses.add(
        responses.POST,
        f"{BASE_URL}/login",
        body="",
        status=200,
        headers={"Set-Cookie": "laravel_session=xyz; Path=/"},
    )

    page1 = {"data": [{"id": 1, "name": "A"}], "meta": {"last_page": 2}}
    page2 = {"data": [{"id": 2, "name": "B"}], "meta": {"last_page": 2}}
    responses.add(responses.GET, f"{BASE_URL}/api/external-objects", json=page1, status=200)
    responses.add(responses.GET, f"{BASE_URL}/api/external-objects", json=page2, status=200)

    client = make_client()
    items = list(client.iter_external_objects(per_page=1))

    assert [item["id"] for item in items] == [1, 2]


@responses.activate
def test_iter_external_objects_stops_on_empty_page():
    responses.add(
        responses.GET,
        f"{BASE_URL}/login",
        body="<html></html>",
        status=200,
        headers={"Set-Cookie": "XSRF-TOKEN=tok; Path=/"},
    )
    responses.add(
        responses.POST,
        f"{BASE_URL}/login",
        body="",
        status=200,
        headers={"Set-Cookie": "laravel_session=xyz; Path=/"},
    )
    responses.add(responses.GET, f"{BASE_URL}/api/external-objects", json={"data": []}, status=200)

    client = make_client()
    items = list(client.iter_external_objects(per_page=50))

    assert items == []
