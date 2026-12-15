"""Small local readiness probe without proxy discovery or third-party imports."""
import http.client
import json

client = http.client.HTTPConnection("127.0.0.1", 8000, timeout=3)
client.request("GET", "/api/v1/health")
response = client.getresponse()
body = json.load(response)
client.close()
if response.status != 200 or body.get("status") != "ok" or body.get("application") != "CostLeak":
    raise SystemExit(1)
