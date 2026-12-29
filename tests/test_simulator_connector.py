"""The optional explanation bridge accepts only the previewed numeric summary."""

import json
import threading
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest

SUMMARY = {
    "method": "triangle",
    "trials": 500,
    "adjustmentPct": -4.57,
    "simulatedWinsPct": 50,
    "modelErrorPct": 7.3,
    "ldfErrorPct": 8.9,
    "observedYears": 3,
}
REQUEST = {
    "provider": "claude",
    "endpoint": "https://gateway.example/v1/messages",
    "model": "example-model",
    "token": "test-only",
    "summary": SUMMARY,
}


@pytest.fixture
def bridge(monkeypatch):
    monkeypatch.syspath_prepend(Path(__file__).resolve().parents[1])
    from simulator import start

    return start


def test_provider_requests_match_preview(bridge, monkeypatch):
    preview = bridge.PROMPT + "\n" + json.dumps(SUMMARY, separators=(",", ":"))
    messages = [{"role": "user", "content": preview}]
    post = Mock(return_value={"content": [{"type": "text", "text": "Explanation"}]})
    monkeypatch.setattr(bridge, "post", post)
    assert bridge.explain(REQUEST) == "Explanation"
    url, headers, body = post.call_args.args
    assert url == REQUEST["endpoint"]
    assert headers["x-api-key"] == REQUEST["token"]
    assert headers["anthropic-version"]
    assert body == {"model": "example-model", "max_tokens": 768, "messages": messages}

    endpoint = "https://gateway.example/v1/chat/completions"
    bearer = {"Authorization": "Bearer test-only"}
    post.return_value = {"choices": [{"message": {"content": "Second"}}]}
    assert bridge.explain(dict(REQUEST, provider="copilot", endpoint=endpoint)) == "Second"
    post.assert_called_with(
        endpoint, bearer, {"model": "example-model", "messages": messages}, internal=False
    )

    post.reset_mock()
    post.side_effect = [{"id": "abc-123"}, {"messages": [{"text": preview}, {"text": "Third"}]}]
    assert (
        bridge.explain(dict(REQUEST, provider="m365", endpoint=bridge.GRAPH, model="")) == "Third"
    )
    create, chat = post.call_args_list
    assert create.args == (bridge.GRAPH, bearer, {})
    assert chat.args == (
        bridge.GRAPH + "/abc-123/chat",
        bearer,
        {
            "message": {"text": preview},
            "locationHint": {"timeZone": "UTC"},
            "contextualResources": {"webContext": {"isWebEnabled": False}},
        },
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"rows": []},
        {"model": "client name"},
        {"provider": "m365", "model": ""},
        {"summary": dict(SUMMARY, filename="claims.csv")},
        {"summary": dict(SUMMARY, method="user prompt")},
        {"summary": dict(SUMMARY, trials=True)},
        {"summary": dict(SUMMARY, simulatedWinsPct=101)},
        {"summary": dict(SUMMARY, adjustmentPct="raw data")},
        {"summary": dict(SUMMARY, modelErrorPct=float("nan"))},
    ],
)
def test_unexpected_content_never_sent(bridge, monkeypatch, changes):
    post = Mock()
    monkeypatch.setattr(bridge, "post", post)
    with pytest.raises(bridge.InvalidRequest):
        bridge.explain({**REQUEST, **changes})
    post.assert_not_called()


def test_company_gateway_is_an_exact_launcher_setting(bridge, monkeypatch):
    gateway = "https://approved.example/v1/messages"
    response = Mock(return_value={"content": [{"type": "text", "text": "OK"}]})
    monkeypatch.setattr(bridge, "post", response)
    with bridge.Server("const PINNED_GATEWAY = null;", gateway) as server:
        assert gateway.encode() in server.page
        with pytest.raises(bridge.InvalidRequest):
            bridge.explain(REQUEST, server.gateway)
        response.assert_not_called()
        assert bridge.explain(dict(REQUEST, endpoint=gateway), server.gateway) == "OK"
        assert response.call_args.kwargs == {"internal": True}


def test_https_public_addresses_only_and_no_redirects(bridge, monkeypatch):
    connect = MagicMock()
    monkeypatch.setattr(bridge.socket, "create_connection", connect)
    lookup = Mock(return_value=[(None, None, None, None, ("127.0.0.1", 443))])
    monkeypatch.setattr(bridge.socket, "getaddrinfo", lookup)
    for url in (
        "http://host.example/path",
        "https://user@host.example/path",
        "https://host.example/path?key=test",
        REQUEST["endpoint"],
    ):
        with pytest.raises(bridge.InvalidRequest):
            bridge.explain(dict(REQUEST, endpoint=url))
    connect.assert_not_called()
    lookup.assert_called_once()

    lookup.return_value = [(None, None, None, None, ("1.1.1.1", 443))]
    connection = Mock()
    connection.return_value.getresponse.return_value.status = 307
    monkeypatch.setattr(bridge, "HTTPSConnection", connection)
    context = Mock()
    monkeypatch.setattr(bridge.ssl, "create_default_context", lambda: context)
    with pytest.raises(bridge.InvalidRequest, match="307"):
        bridge.explain(REQUEST)
    connect.assert_called_once_with(("1.1.1.1", 443), timeout=10)
    assert context.wrap_socket.call_args.kwargs["server_hostname"] == "gateway.example"
    connection.return_value.request.assert_called_once()


def test_loopback_only_origin_checks_and_error_redaction(bridge, monkeypatch, capsys):
    post = Mock(return_value={"content": [{"type": "text", "text": "OK"}]})
    monkeypatch.setattr(bridge, "post", post)
    with bridge.Server("connect-src 'none'\nconst LOCAL_BRIDGE = false;") as server:
        assert server.server_address[0] == "127.0.0.1"
        thread = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        headers = {
            "Origin": "http://" + server.host,
            "X-LDF-Simulator": "1",
            "Content-Type": "application/json",
        }

        def send(method="POST", path="/explain", extra=None):
            conn = HTTPConnection(server.host, timeout=2)
            data = json.dumps(REQUEST) if method == "POST" else None
            conn.request(method, path, body=data, headers=headers | (extra or {}))
            response = conn.getresponse()
            assert response.getheader("Cache-Control") == "no-store"
            assert response.getheader("Access-Control-Allow-Origin") is None
            return response.status, response.read().decode()

        try:
            assert send("GET", "/") == (200, "connect-src 'self'\nconst LOCAL_BRIDGE = true;")
            assert send("GET", "/start.py")[0] == 404
            for invalid in (
                {"Origin": "null"},
                {"Host": "localhost"},
                {"X-LDF-Simulator": "0"},
                {"Content-Type": "text/plain"},
            ):
                assert send(extra=invalid)[0] == 403
            post.assert_not_called()
            assert send() == (200, json.dumps({"text": "OK"}))
            post.side_effect = RuntimeError(REQUEST["token"])
            status, body = send()
            assert status == 502 and REQUEST["token"] not in body
        finally:
            server.shutdown()
            thread.join(timeout=1)
    captured = capsys.readouterr()
    assert captured.out == captured.err == ""
