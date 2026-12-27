"""Read-only local checks from inside the web container. No remote endpoints."""
import os
from http.client import HTTPConnection

LANGUAGES = ("ar", "fr", "en")
PAGES = ("", "login/", "help/", "try/")


def check(host, port=10000):
    urls = [("/healthz/", None)]
    urls += [(f"/{language}/{page}", language) for language in LANGUAGES for page in PAGES]
    for path, language in urls:
        conn = HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            conn.request("GET", path, headers={"Host": host, "X-Forwarded-Proto": "https"})
            response = conn.getresponse()
            if response.status != 200:
                raise RuntimeError(f"{path} HTTP {response.status}")
            if language:
                markup = response.read().decode("utf-8")
                direction = "rtl" if language == "ar" else "ltr"
                if (f'<html lang="{language}" dir="{direction}"' not in markup
                        or "<main" not in markup or "</html>" not in markup):
                    raise RuntimeError(f"{path} missing page, language or direction")
        finally:
            conn.close()
    print(f"PASS: {len(urls)} internal responses including {len(urls) - 1} localized HTML pages")


if __name__ == "__main__":
    check(os.environ["DJANGO_ALLOWED_HOSTS"].split(",")[0])

