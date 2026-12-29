"""Open the simulator locally. Only an explicit explanation request uses a provider."""

import argparse
import ipaddress
import json
import math
import re
import socket
import ssl
import webbrowser
from contextlib import closing, suppress
from http.client import HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

GRAPH = "https://graph.microsoft.com/beta/copilot/conversations"
OFFICE_NETWORKS = tuple(
    ipaddress.ip_network(cidr)
    for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")
)
PROMPT = (
    "Explain this loss development simulation in plain English in under 150 words. "
    "Compare the account method with plain LDF. simulatedWinsPct counts strictly smaller "
    "absolute account errors as a percentage of all trials. Each error percentage divides "
    "total absolute account error by total simulated ultimate loss. observedYears counts "
    "years with known outcomes. Mention assumptions, ties and limitations. Simulation alone "
    "cannot establish accuracy on real accounts. Use only the supplied summary. Do not "
    "request raw data or recommend a reserve."
)


class InvalidRequest(ValueError):
    """Only fixed, locally generated error messages may reach the browser."""


def require(condition, message):
    if not condition:
        raise InvalidRequest(message)


def prompt(summary):
    """Only the method, counts and four numeric percentages can leave the machine."""
    fields = {"adjustmentPct", "simulatedWinsPct", "modelErrorPct", "ldfErrorPct"}
    error = "Invalid summary. Run the simulation again."
    require(
        isinstance(summary, dict)
        and summary.keys() == fields | {"method", "trials", "observedYears"},
        error,
    )
    require(summary["method"] in ("triangle", "ldf"), error)
    for key in ("trials", "observedYears"):
        require(type(summary[key]) is int and 0 <= summary[key] <= 10_000_000, error)
    require(summary["trials"] > 0 and summary["observedYears"] <= 10, error)
    for key in fields:
        value = summary[key]
        if key == "adjustmentPct" and value is None:
            continue
        require(type(value) in (int, float) and math.isfinite(value), error)
        require(key == "adjustmentPct" or value >= 0, error)
    require(summary["simulatedWinsPct"] <= 100, error)
    return PROMPT + "\n" + json.dumps(summary, separators=(",", ":"), allow_nan=False)


def connect(host, *, internal=False):
    # Resolve once and connect to that exact address, preserving the hostname for TLS.
    addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    ips = [ipaddress.ip_address(item[4][0]) for item in addresses]
    require(
        ips
        and all(
            (ip.is_global and not ip.is_multicast)
            or (internal and any(ip in network for network in OFFICE_NETWORKS))
            for ip in ips
        ),
        "Use public HTTPS or configure your approved company URL with --gateway.",
    )
    for ip in ips:
        with suppress(OSError):
            return socket.create_connection((str(ip), 443), timeout=10)
    raise InvalidRequest("Could not reach that endpoint.")


def validate_endpoint(url):
    target = urlsplit(url)
    host = target.hostname
    require(
        url.startswith("https://")
        and re.fullmatch(r"[a-zA-Z0-9.-]+(?::443)?", target.netloc)
        and host
        and "." in host
        and target.path.startswith("/")
        and not target.fragment
        and (not target.query or re.fullmatch(r"api-version=[a-zA-Z0-9.-]+", target.query))
        and re.fullmatch(r"[!-~]+", url)
        and "\\" not in url,
        "Use a full HTTPS endpoint on port 443 without embedded credentials.",
    )
    return target


def post(url, headers, data, *, internal=False):
    """Use a direct, verified TLS connection. No redirects, proxies or ambient credentials."""
    target = validate_endpoint(url)
    host = target.hostname
    path = target.path + ("?" + target.query if target.query else "")
    context = ssl.create_default_context()
    with (
        closing(HTTPSConnection(host, context=context)) as conn,
        connect(host, internal=internal) as raw,
    ):
        raw.settimeout(45)
        conn.sock = context.wrap_socket(raw, server_hostname=host)
        conn.request(
            "POST", path, json.dumps(data), {"Content-Type": "application/json", **headers}
        )
        reply = conn.getresponse()
        require(
            200 <= reply.status < 300,
            f"Provider returned HTTP {reply.status}. Check the endpoint and access.",
        )
        body = reply.read(1_000_001)
        require(len(body) <= 1_000_000, "The provider response was too large.")
        return json.loads(body)


def explain(request, gateway=None):
    require(
        isinstance(request, dict)
        and request.keys() == {"provider", "endpoint", "model", "token", "summary"}
        and all(isinstance(v, str) for k, v in request.items() if k != "summary"),
        "Invalid connector settings.",
    )
    provider, endpoint, model, token = (
        request[k] for k in ("provider", "endpoint", "model", "token")
    )
    require(provider in ("claude", "copilot", "m365"), "Choose a connector.")
    if gateway:
        require(
            provider != "m365" and endpoint == gateway,
            "The launcher is restricted to the configured gateway.",
        )
    require(re.fullmatch(r"[!-~]+", token), "Enter an API key or access token.")
    text = prompt(request["summary"])
    bearer = {"Authorization": "Bearer " + token}
    if provider == "m365":
        require(endpoint == GRAPH and not model, "Use the Microsoft Graph conversations endpoint.")
        conversation = post(GRAPH, bearer, {})["id"]
        require(re.fullmatch(r"[A-Za-z0-9_-]+", conversation), "Invalid conversation ID.")
        result = post(
            f"{GRAPH}/{conversation}/chat",
            bearer,
            {
                "message": {"text": text},
                "locationHint": {"timeZone": "UTC"},
                "contextualResources": {"webContext": {"isWebEnabled": False}},
            },
        )
        answer = result["messages"][-1]["text"]
    else:
        require(re.fullmatch(r"[A-Za-z0-9._:/-]{1,256}", model), "Enter a model ID.")
        body = {"model": model, "messages": [{"role": "user", "content": text}]}
        if provider == "claude":
            headers = {"x-api-key": token, "anthropic-version": "2023-06-01"}
            result = post(endpoint, headers, {**body, "max_tokens": 768}, internal=bool(gateway))
            answer = "\n".join(b["text"] for b in result["content"] if b["type"] == "text")
        else:
            result = post(endpoint, bearer, body, internal=bool(gateway))
            answer = result["choices"][0]["message"]["content"]
    require(
        isinstance(answer, str) and answer.strip() and token not in answer and answer != text,
        "The provider did not return an explanation.",
    )
    return answer


class Server(ThreadingHTTPServer):
    def __init__(self, html, gateway=None):
        self.gateway = gateway
        if gateway:
            validate_endpoint(gateway)
            literal = json.dumps(gateway).replace("<", r"\u003c")
            html = html.replace(
                "const PINNED_GATEWAY = null;", f"const PINNED_GATEWAY = {literal};"
            )
        self.page = (
            html.replace("connect-src 'none'", "connect-src 'self'")
            .replace("const LOCAL_BRIDGE = false;", "const LOCAL_BRIDGE = true;")
            .encode("utf-8")
        )
        super().__init__(("127.0.0.1", 0), Handler)
        self.host = f"127.0.0.1:{self.server_port}"

    def handle_error(self, request, client_address):
        pass  # No tracebacks with provider data.


class Handler(BaseHTTPRequestHandler):
    timeout = 15

    def log_message(self, *args):
        pass  # No request logs.

    def reply(self, status, payload):
        html = isinstance(payload, bytes)
        data = payload if html else json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header(
            "Content-Type", ("text/html" if html else "application/json") + "; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path != "/" or self.headers.get_all("Host") != [self.server.host]:
            return self.reply(404, {"error": "Page unavailable."})
        self.reply(200, self.server.page)

    def do_POST(self):
        if (
            self.path != "/explain"
            or self.headers.get_all("Host") != [self.server.host]
            or self.headers.get_all("Origin") != ["http://" + self.server.host]
            or self.headers.get_all("X-LDF-Simulator") != ["1"]
            or self.headers.get_content_type() != "application/json"
            or "Transfer-Encoding" in self.headers
        ):
            return self.reply(403, {"error": "Use the local simulator to send a summary."})
        lengths = self.headers.get_all("Content-Length", [])
        if (
            len(lengths) != 1
            or not re.fullmatch(r"[0-9]{1,5}", lengths[0])
            or int(lengths[0]) > 32768
        ):
            return self.reply(413, {"error": "Invalid request size."})
        try:
            request = json.loads(self.rfile.read(int(lengths[0])))
            answer = explain(request, self.server.gateway)
        except InvalidRequest as exc:
            return self.reply(400, {"error": str(exc)})
        except Exception:
            # Exceptions can include credentials, provider content or private URLs.
            return self.reply(502, {"error": "Could not get a valid reply. Check the connector."})
        self.reply(200, {"text": answer})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--gateway",
        help="Restrict explanations to one approved HTTPS URL, including intranet gateways.",
    )
    args = parser.parse_args()
    page = Path(__file__).with_name("ldf-simulator.html")
    if not page.exists() and page.parent.name == "simulator":
        page = page.parent.parent / "downloads" / page.name
    if not page.is_file():
        parser.error("Extract the entire ZIP and keep the HTML file beside start.py.")
    try:
        server = Server(page.read_text(encoding="utf-8"), args.gateway)
    except ValueError:
        parser.error("Use a complete HTTPS gateway URL with a path and no credentials.")
    with server:
        url = f"http://{server.host}/"
        print(f"Open {url} in a browser. Press Ctrl+C in this window to stop.", flush=True)
        webbrowser.open(url)
        with suppress(KeyboardInterrupt):
            server.serve_forever()


if __name__ == "__main__":
    main()
