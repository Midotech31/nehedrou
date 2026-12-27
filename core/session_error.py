"""Explain a rejected form without replaying it or rendering submitted data."""
from django.shortcuts import render
from django.views.decorators.cache import never_cache


@never_cache
def csrf_failure(request, reason=""):
    match = request.resolver_match
    return render(request, "csrf_failure.html", {
        "signin": bool(match and match.url_name == "login"),
    }, status=403)
