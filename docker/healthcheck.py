from urllib.request import Request, urlopen

request = Request(
    "http://127.0.0.1:8000/login/",
    headers={"Host": "localhost:8443", "X-Forwarded-Proto": "https"},
)
with urlopen(request, timeout=3) as response:
    if response.status != 200 or response.url != request.full_url:
        raise SystemExit("Backend readiness requires a direct 200 login response.")
