import http.client
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from cli.replay_serve import create_server


class ReplayHealthTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        archive = Path(self.directory.name) / 'fictional.warc'
        archive.write_bytes(b'fictional archive')
        self.server = create_server(archive)
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.directory.cleanup()

    def request(self, method, path, host=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        try:
            connection.request(method, path, headers={'Host': host or self.server.authority})
            response = connection.getresponse()
            return response.status, response.read(), response.getheader('Cache-Control')
        finally:
            connection.close()

    def test_health_is_empty_and_bound_to_the_exact_session(self):
        self.assertEqual(self.request('GET', self.server.scope + 'health'), (204, b'', 'no-store'))
        self.assertEqual(self.request('GET', self.server.scope + 'health', 'localhost')[0], 421)
        self.assertEqual(self.request('GET', '/other/health')[0], 404)
        self.assertEqual(self.request('GET', self.server.scope + 'health?extra=1')[0], 404)
        self.assertEqual(self.request('POST', self.server.scope + 'health')[0], 404)


if __name__ == '__main__':
    unittest.main()
