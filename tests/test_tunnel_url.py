import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from core.network import tunnel_url  # noqa: E402

SKIP = 'serveo-skip-browser-warning=true'


class TunnelUrlTest(unittest.TestCase):
    def test_serveo_hosts_get_skip_param(self):
        cases = [
            ('https://daxtromn.serveousercontent.com/',
             'https://daxtromn.serveousercontent.com/?' + SKIP),
            ('https://daxtromn.serveousercontent.com/api/auth/status?_t=1',
             'https://daxtromn.serveousercontent.com/api/auth/status?_t=1&' + SKIP),
            ('https://serveo.net/x', 'https://serveo.net/x?' + SKIP),
            ('https://daxtromn.serveousercontent.com/a#frag',
             'https://daxtromn.serveousercontent.com/a?' + SKIP + '#frag'),
        ]
        for raw, want in cases:
            self.assertEqual(tunnel_url(raw), want, raw)

    def test_other_hosts_unchanged(self):
        for raw in ['http://192.168.1.5:18899/', 'https://example.com/',
                    'https://evil-serveo.net.example.com/',
                    'https://daxtromn.serveousercontent.com/?' + SKIP]:
            self.assertEqual(tunnel_url(raw), raw, raw)


if __name__ == '__main__':
    unittest.main()
