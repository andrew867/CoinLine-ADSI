"""Exercise the fixture's real TLS chain using strict certificate validation."""

import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import socket
import ssl
import tempfile
import threading
import unittest

from live_shadybank_external import certificates


class ExternalBankTLS(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.root = Path(cls.directory.name)
        certificates(cls.root)

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header('Content-Length', '2')
                self.end_headers()
                self.wfile.write(b'OK')

            def log_message(self, *args):
                pass

        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cls.root / 'server.pem', cls.root / 'server.key')
        cls.server.socket = context.wrap_socket(cls.server.socket, server_side=True)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        cls.directory.cleanup()

    def context(self, trusted):
        context = ssl.create_default_context(cafile=str(self.root / 'ca.pem') if trusted else None)
        context.verify_flags |= ssl.VERIFY_X509_STRICT
        return context

    def request(self, trusted):
        client = http.client.HTTPSConnection('localhost', self.server.server_port,
                                             context=self.context(trusted), timeout=2)
        try:
            client.request('GET', '/')
            response = client.getresponse()
            return response.status, response.read()
        finally:
            client.close()

    def test_untrusted_certificate_rejected(self):
        with self.assertRaises(ssl.SSLCertVerificationError):
            self.request(False)

    def test_explicit_ca_works_with_strict_verifier(self):
        self.assertEqual(self.request(True), (200, b'OK'))

    def test_trusted_ca_does_not_bypass_hostname_check(self):
        with socket.create_connection(('127.0.0.1', self.server.server_port), timeout=2) as raw:
            with self.assertRaises(ssl.SSLCertVerificationError):
                self.context(True).wrap_socket(raw, server_hostname='different.invalid')


if __name__ == '__main__':
    unittest.main()
