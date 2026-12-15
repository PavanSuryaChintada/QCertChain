"""Part A: the decoy router, its event schema, OpenCanary normalisation and the log reader. No database."""
import json

import httpx
import pytest

from services.decoy.app import FIXED_LEN, ROUTES, create_app
from services.decoy.events import normalize_opencanary, redact_headers
from services.decoy.ingest import read_new, to_events

TEST_IP = "203.0.113.7"


def client(tmp_path, ip=TEST_IP):
    app = create_app(tmp_path / "decoy.jsonl")
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=(ip, 40000)), base_url="http://decoy")


def events(tmp_path):
    p = tmp_path / "decoy.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []


@pytest.mark.parametrize("path", sorted(ROUTES))
async def test_decoy_routes_are_non_200_with_a_fixed_length_body_that_reflects_nothing(tmp_path, path):
    async with client(tmp_path) as c:
        a = await c.get(path)
        b = await c.post(path + "?q=<script>reflect-me</script>", content=b"reflect-me" * 50)
    assert a.status_code in (403, 404) and a.status_code == b.status_code
    assert len(a.content) == len(b.content) == FIXED_LEN and a.content == b.content
    assert b"reflect-me" not in b.content


async def test_unknown_paths_are_404_and_logged_too(tmp_path):
    async with client(tmp_path) as c:
        r = await c.get("/phpmyadmin/")
    assert r.status_code == 404 and len(r.content) == FIXED_LEN
    assert events(tmp_path)[0]["path"] == "/phpmyadmin/"


async def test_one_event_per_request_with_the_required_fields_and_no_secrets(tmp_path):
    secret_body = b"user=admin&password=Hunter2-real-password"
    async with client(tmp_path) as c:
        await c.post("/api/v1/admin/export?api_key=QV-secret-value&x=1", content=secret_body,
                     headers={"Authorization": "Bearer real-looking-secret", "Cookie": "session=s3cr3t",
                              "X-API-Key": "k-123", "User-Agent": "sqlmap/1.7", "X-Forwarded-For": "198.51.100.9"})
    [ev] = events(tmp_path)
    assert ev["source"] == "decoy_router" and ev["kind"] == "probe"
    assert ev["event_uid"].startswith("dr:") and ev["occurred_at"].endswith("+00:00")
    assert ev["source_ip"] == TEST_IP                      # the TCP peer, never X-Forwarded-For
    assert ev["method"] == "POST" and ev["path"] == "/api/v1/admin/export" and ev["user_agent"] == "sqlmap/1.7"
    h = ev["headers"]
    assert h["authorization"] == h["cookie"] == h["x-api-key"] == "[redacted]"
    assert h["x-forwarded-for"] == "198.51.100.9"           # recorded as data, not trusted
    assert ev["detail"]["query_keys"] == ["api_key", "x"]   # names only: no query values are stored
    raw = (tmp_path / "decoy.jsonl").read_text(encoding="utf-8")
    for secret in ("Hunter2", "real-looking-secret", "s3cr3t", "k-123", "QV-secret-value"):
        assert secret not in raw
    import hashlib
    assert ev["body_sha256"] == hashlib.sha256(secret_body).hexdigest()


def test_header_values_are_truncated_and_bounded():
    h = redact_headers([("x-long", "a" * 5000)] + [(f"h{i}", "v") for i in range(100)])
    assert len(h["x-long"]) == 200 and len(h) == 40


def test_opencanary_lines_are_normalised_and_credentials_hashed():
    login = {"dst_host": "172.31.66.11", "dst_port": 8081, "local_time": "2026-12-14 10:00:00.000001",
             "logdata": {"HOSTNAME": "nas", "PATH": "/index.html", "SKIN": "nasLogin", "USERAGENT": "curl/8",
                         "USERNAME": "admin", "PASSWORD": "Hunter2"},
             "logtype": 3001, "node_id": "qcertchain-canary-1", "src_host": "203.0.113.7", "src_port": 51000,
             "utc_time": "2026-12-14 10:00:00.000001"}
    ev = normalize_opencanary(login)
    assert ev.source == "opencanary" and ev.kind == "probe" and ev.source_ip == "203.0.113.7"
    assert ev.path == "/index.html" and ev.user_agent == "curl/8" and ev.detail["service"] == "http"
    assert ev.occurred_at.startswith("2026-12-14T10:00:00")
    assert "Hunter2" not in ev.to_json() and "admin" not in json.dumps(ev.detail["fields"])
    assert len(ev.detail["credential_sha256"]) == 64
    assert normalize_opencanary(login).event_uid == ev.event_uid           # re-ingesting is idempotent
    assert normalize_opencanary({"logtype": 1001, "src_host": "", "logdata": {"msg": "started"}}) is None


def test_read_new_resumes_from_the_offset_and_waits_for_a_complete_line(tmp_path):
    p = tmp_path / "decoy.jsonl"
    p.write_text('{"a": 1}\n{"b": 2}\n{"c": 3', encoding="utf-8")
    lines, off = read_new(p, 0)
    assert lines == [{"a": 1}, {"b": 2}]
    with p.open("a", encoding="utf-8") as f:
        f.write("}\n")
    lines, off2 = read_new(p, off)
    assert lines == [{"c": 3}] and off2 == p.stat().st_size
    p.write_text('{"d": 4}\n', encoding="utf-8")            # rotated: shorter than the offset -> from the start
    assert read_new(p, off2)[0] == [{"d": 4}]
    assert read_new(tmp_path / "missing.jsonl", 10) == ([], 0)


async def test_router_lines_round_trip_through_the_ingest_normaliser(tmp_path):
    async with client(tmp_path) as c:
        await c.get("/.env")
    [ev] = to_events("decoy_router", events(tmp_path))
    assert ev.path == "/.env" and ev.source_ip == TEST_IP and ev.kind == "probe"


def test_the_decoy_has_no_way_to_call_out():
    """No outbound calls from the decoy: its code imports no network client (the Docker network is internal too)."""
    import ast
    from pathlib import Path
    clients = {"httpx", "requests", "urllib.request", "http.client", "socket", "smtplib", "aiohttp", "web3", "redis",
               "sqlalchemy", "psycopg"}
    for f in ("services/decoy/app.py", "services/decoy/events.py", "services/honeytoken/__init__.py"):
        tree = ast.parse(Path(f).read_text(encoding="utf-8"))
        mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | \
               {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        assert not {m for m in mods if m and m.split(".")[0] in {c.split(".")[0] for c in clients}
                    and m != "urllib.parse"}, f
