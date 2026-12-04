import math

import pytest

import main


@pytest.fixture
def client():
    main.app.config["TESTING"] = True
    with main.app.test_client() as c:
        yield c


def post(client, payload=None, **kwargs):
    return client.post("/calculate", json=payload, **kwargs)


def test_index(client):
    r = client.get("/")
    assert r.status_code == 200
    assert b"MAC Collision Probability" in r.data
    assert b"chart-4.6.2.umd.min.js" in r.data


def test_static_assets(client):
    for path in ("/static/js/app.js", "/static/css/style.css",
                 "/static/js/vendor/chart-4.6.2.umd.min.js"):
        r = client.get(path)
        assert r.status_code == 200, path
        r.close()


def test_security_headers(client):
    r = client.get("/")
    csp = r.headers["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "script-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert r.headers["Strict-Transport-Security"].startswith("max-age=")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"


def test_calculate_defaults(client):
    r = post(client, {})
    assert r.status_code == 200
    body = r.get_json()
    assert body["bits"] == 32
    assert body["stations"] == 2000
    assert body["probability"] == pytest.approx(0.000465320, rel=1e-6)
    assert body["one_in"] == pytest.approx(2149.058, rel=1e-6)


def test_calculate_two_stations_is_one_over_n(client):
    body = post(client, {"bits": 48, "stations": 2}).get_json()
    assert body["probability"] == pytest.approx(2.0**-48, rel=1e-12)


def test_calculate_matches_exact_formula():
    for bits, stations in [(1, 2), (8, 20), (16, 300), (24, 5000), (48, 100_000)]:
        n = 2**bits
        pairs = stations * (stations - 1) // 2
        exact = 1 - math.exp(pairs * math.log((n - 1) / n))
        assert main.collision_probability(bits, stations) == pytest.approx(exact, rel=1e-9)


def test_calculate_accepts_numeric_strings(client):
    r = post(client, {"bits": "16", "stations": "100"})
    assert r.status_code == 200
    assert r.get_json()["bits"] == 16


@pytest.mark.parametrize("payload", [
    {"bits": 0},
    {"bits": 49},
    {"bits": 2000},
    {"bits": -1},
    {"stations": 1},
    {"stations": 100_001},
    {"stations": 10**12},
    {"bits": "abc"},
    {"bits": 3.5},
    {"bits": True},
    {"bits": None},
    {"bits": [32]},
])
def test_calculate_rejects_bad_values(client, payload):
    r = post(client, payload)
    assert r.status_code == 400
    assert "error" in r.get_json()


@pytest.mark.parametrize("body", [b"not json", b"[1, 2]", b"42", b""])
def test_calculate_rejects_bad_body(client, body):
    r = client.post("/calculate", data=body, content_type="application/json")
    assert r.status_code == 400


def test_calculate_get_not_allowed(client):
    assert client.get("/calculate").status_code == 405
