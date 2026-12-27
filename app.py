"""Run Business Decision Copilot locally with Python 3.10+."""

import csv
import json
import os
from html import escape
from http import HTTPStatus
from pathlib import Path
from urllib.error import URLError
from socketserver import ThreadingMixIn
from urllib.request import Request, urlopen
from wsgiref.simple_server import WSGIServer, make_server

from analytics import analyze, parse_sales

ROOT = Path(__file__).resolve().parent
DATA_FILES = {
    "dataco": "dataco-business-decision-copilot.csv",
    "sample": "data/sample-sales.csv",
}
DATASETS = {
    name: (ROOT / path).read_text(encoding="utf-8") for name, path in DATA_FILES.items()
}
ASSETS = {
    "/": ("web/index.html", "text/html; charset=utf-8"),
    "/styles.css": ("web/styles.css", "text/css; charset=utf-8"),
    "/app.js": ("web/app.js", "text/javascript; charset=utf-8"),
    "/sample-sales.csv": (DATA_FILES["sample"], "text/csv; charset=utf-8"),
    "/dataco-business-decision-copilot.csv": (DATA_FILES["dataco"], "text/csv; charset=utf-8"),
}
MAX_BODY = 2_500_000


def ai_summary(result, currency):
    key, model = os.getenv("OPENAI_API_KEY"), os.getenv("OPENAI_MODEL")
    if not key or not model:
        raise ValueError("Set OPENAI_API_KEY and OPENAI_MODEL on the server to enable AI summaries.")
    facts = {
        "currency": currency, "period": result["period"], "baseline": result["baseline"],
        "scenarios": dict(zip(("A", "B"), result["scenarios"])),
        "monthly_totals": [{k: v for k, v in month.items() if k != "units"} for month in result["months"][-12:]],
    }
    payload = {
        "model": model, "store": False,
        "instructions": (
            "Write a concise business briefing of at most four sentences. Compare baseline, "
            "Scenario A and Scenario B using the supplied aggregate data. Treat scenarios as "
            "hypothetical and suggest a sensible validation step. Do not invent numbers or causes."
        ),
        "input": json.dumps(facts), "max_output_tokens": 800,
    }
    request = Request(
        "https://api.openai.com/v1/responses", data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    with urlopen(request, timeout=30) as response:
        answer = json.load(response)
    summary = "\n".join(
        part["text"] for item in answer.get("output", []) if item.get("type") == "message"
        for part in item.get("content", []) if part.get("type") == "output_text"
    ).strip()
    if not summary:
        raise RuntimeError("AI returned no briefing.")
    return summary


def json_response(status, data):
    return status, json.dumps(data, allow_nan=False).encode(), "application/json"


def route_request(environ):
    path = environ["PATH_INFO"]
    method = environ["REQUEST_METHOD"]
    if method in ("GET", "HEAD"):
        origin = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
        if path == "/robots.txt":
            rules = "User-agent: *\nAllow: /\n"
            if origin:
                rules += f"Sitemap: {origin}/sitemap.xml\n"
            return 200, rules.encode(), "text/plain; charset=utf-8"
        if origin and path == "/sitemap.xml":
            xml = ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                   f'<url><loc>{escape(origin)}/</loc></url></urlset>')
            return 200, xml.encode(), "application/xml; charset=utf-8"
        if path == "/":
            page = (ROOT / ASSETS[path][0]).read_text(encoding="utf-8")
            tags = ['<meta name="description" content="Explore DataCo sales or upload a CSV to compare how pricing, volume and cost changes affect gross profit and margin.">']
            if origin:
                tags.append(f'<link rel="canonical" href="{escape(origin)}/">')
            token = os.getenv("GOOGLE_SITE_VERIFICATION")
            if token:
                tags.append(f'<meta name="google-site-verification" content="{escape(token)}">')
            page = page.replace("</head>", "\n".join(tags) + "\n</head>", 1)
            return 200, page.encode(), ASSETS[path][1]
        if path == "/health":
            return json_response(200, {"status": "ok"})
        if path == "/api/config":
            return json_response(200, {
                "aiEnabled": bool(os.getenv("OPENAI_API_KEY") and os.getenv("OPENAI_MODEL")),
            })
        if path not in ASSETS:
            return json_response(404, {"error": "Page not found."})
        file, content_type = ASSETS[path]
        return 200, (ROOT / file).read_bytes(), content_type

    if method != "POST" or path not in {"/api/analyze", "/api/briefing"}:
        return json_response(404, {"error": "Endpoint not found."})
    if environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower() != "application/json":
        return json_response(415, {"error": "Use an application/json request."})

    try:
        size = int(environ.get("CONTENT_LENGTH") or "0")
        if size < 1 or size > MAX_BODY:
            return json_response(413, {"error": "Request must be between 1 byte and 2.5 MB."})
        data = json.loads(environ["wsgi.input"].read(size))
        if not isinstance(data, dict):
            raise ValueError("Supply a JSON object.")
        source = data.get("csv")
        if source is not None and not isinstance(source, str):
            raise ValueError("CSV must be text.")
        if source is None:
            dataset = data.get("dataset", "sample")
            if dataset not in ("dataco", "sample"):
                raise ValueError("Choose an available dataset.")
            source = DATASETS[dataset]
        result = analyze(parse_sales(source), data.get("filters"), data.get("scenarios"))
        if path == "/api/briefing":
            currency = data.get("currency")
            if currency not in ("INR", "USD", "EUR", "GBP") or not result["baseline"]:
                raise ValueError("Select a currency and an analysis with sales data.")
            return json_response(200, {"summary": ai_summary(result, currency)})
        return json_response(200, result)
    except (ValueError, csv.Error, RecursionError) as error:
        return json_response(400, {"error": str(error)})
    except (URLError, TimeoutError, RuntimeError):
        return json_response(502, {"error": "The AI briefing is unavailable. Check the server configuration and try again."})


def application(environ, start_response):
    status, body, content_type = route_request(environ)
    start_response(
        f"{status} {HTTPStatus(status).phrase}",
        [
            ("Content-Type", content_type),
            ("Content-Length", str(len(body))),
            ("X-Content-Type-Options", "nosniff"),
            ("Cache-Control", "no-store"),
            ("Content-Security-Policy", "default-src 'self'; style-src 'self'; object-src 'none'; frame-ancestors 'none'"),
        ],
    )
    return [b"" if environ["REQUEST_METHOD"] == "HEAD" else body]


class LocalServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    with make_server("127.0.0.1", port, application, server_class=LocalServer) as server:
        print(f"Business Decision Copilot is running at http://127.0.0.1:{port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
