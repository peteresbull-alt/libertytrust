"""
SEO plumbing: robots.txt, sitemap.xml, canonical-URL context and
X-Robots-Tag headers that keep private / duplicate pages out of search indexes.
"""
from urllib.parse import urlparse

from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.http import HttpResponse
from django.urls import reverse
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET


def site_url():
    return settings.SITE_URL.rstrip("/")


def canonical_host():
    return urlparse(site_url()).hostname or ""


# Pages that search engines may index. Everything else (dashboard, accounts,
# transfers, admin, API, OTP …) is private and gets `noindex`.
PUBLIC_URL_NAMES = ("landing_home", "register", "login")


def public_paths():
    return {reverse(name) for name in PUBLIC_URL_NAMES}


# ---------------------------------------------------------------------------
# Template context
# ---------------------------------------------------------------------------
def seo_context(request):
    base = site_url()
    return {
        "SITE_URL": base,
        "canonical_url": f"{base}{request.path}",
    }


# ---------------------------------------------------------------------------
# robots.txt
# ---------------------------------------------------------------------------
@require_GET
@cache_control(max_age=86400, public=True)
def robots_txt(request):
    host = (request.get_host() or "").split(":")[0]
    if host != canonical_host() and not settings.DEBUG:
        # Preview / *.vercel.app hosts must never compete with the real domain.
        lines = ["User-agent: *", "Disallow: /"]
    else:
        lines = [
            "User-agent: *",
            "Allow: /$",
            "Allow: /login/",
            "Allow: /register/",
            "Allow: /static/",
            "Disallow: /admin/",
            "Disallow: /api/",
            "Disallow: /dashboard/",
            "Disallow: /accounts/",
            "Disallow: /cards/",
            "Disallow: /transactions/",
            "Disallow: /transfer/",
            "Disallow: /beneficiaries/",
            "Disallow: /profile/",
            "Disallow: /notifications/",
            "Disallow: /support/",
            "Disallow: /verify-otp/",
            "Disallow: /logout/",
            "",
            f"Sitemap: {site_url()}/sitemap.xml",
        ]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain")


# ---------------------------------------------------------------------------
# sitemap.xml
# ---------------------------------------------------------------------------
class StaticPagesSitemap(Sitemap):
    protocol = "https"
    _meta = {
        "landing_home": (1.0, "weekly"),
        "register": (0.8, "monthly"),
        "login": (0.6, "monthly"),
    }

    def items(self):
        return list(PUBLIC_URL_NAMES)

    def location(self, item):
        return reverse(item)

    def priority(self, item):
        return self._meta[item][0]

    def changefreq(self, item):
        return self._meta[item][1]

    def get_domain(self, site=None):
        # Always advertise the canonical domain, whatever host served the request.
        return canonical_host()


sitemaps = {"pages": StaticPagesSitemap}


# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------
class SEOHeadersMiddleware:
    """
    Adds `X-Robots-Tag: noindex, nofollow` to:
      * every response served from a non-canonical host (e.g. *.vercel.app),
      * every private page (anything not in PUBLIC_URL_NAMES / sitemap / robots / static).
    """

    ALWAYS_OK_PREFIXES = ("/static/", "/media/")
    ALWAYS_OK_PATHS = ("/robots.txt", "/sitemap.xml", "/favicon.ico")

    def __init__(self, get_response):
        self.get_response = get_response
        self._public = None

    def __call__(self, request):
        response = self.get_response(request)
        if self._public is None:
            self._public = public_paths()

        path = request.path
        host = (request.get_host() or "").split(":")[0]
        wrong_host = not settings.DEBUG and host != canonical_host()
        private = not (
            path in self._public
            or path in self.ALWAYS_OK_PATHS
            or path.startswith(self.ALWAYS_OK_PREFIXES)
        )
        if wrong_host or private:
            response.setdefault("X-Robots-Tag", "noindex, nofollow")
        return response
