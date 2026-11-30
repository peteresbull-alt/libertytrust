"""
SMTP backend that verifies the mail server's TLS certificate against certifi's
CA bundle instead of the OS store.

Namecheap Private Email's chain ends at a root (SSL.com TLS RSA Root CA 2022 /
SecureTrust) that some Windows machines don't have, which makes the default
backend fail with CERTIFICATE_VERIFY_FAILED. Verification stays fully enabled.
"""
import ssl

import certifi
from django.core.mail.backends.smtp import EmailBackend as DjangoSMTPBackend
from django.utils.functional import cached_property


class EmailBackend(DjangoSMTPBackend):
    @cached_property
    def ssl_context(self):
        ctx = ssl.create_default_context(cafile=certifi.where())
        if self.ssl_certfile or self.ssl_keyfile:
            ctx.load_cert_chain(self.ssl_certfile, self.ssl_keyfile)
        return ctx
