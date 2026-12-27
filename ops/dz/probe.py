from http.client import HTTPConnection
import os

client = HTTPConnection("127.0.0.1", 10000, timeout=4)
client.request("GET", "/healthz/", headers={
    "Host": os.environ["DJANGO_ALLOWED_HOSTS"].split(",")[0],
    "X-Forwarded-Proto": "https",
})
if client.getresponse().status != 200:
    raise SystemExit(1)
