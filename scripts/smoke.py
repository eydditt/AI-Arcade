
"""Read-only public boundary smoke check. No login, secrets or AI calls."""

import argparse
import json
import urllib.request
import urllib.error
from urllib.parse import urlsplit

parser = argparse.ArgumentParser()
parser.add_argument('--url', default='http://127.0.0.1:3100')
parser.add_argument('--origin', default=None)
args = parser.parse_args()


def probe(base, path, method, expected):
    base = base.rstrip('/')

    try:
        headers = {'Content-Type': 'application/json'}

        if method == 'POST':
            parsed = urlsplit(base)
            headers['Origin'] = args.origin or f'{parsed.scheme}://{parsed.netloc}'

        request = urllib.request.Request(
            base + path,
            data=b'{}' if method == 'POST' else None,
            method=method,
            headers=headers
        )

        with urllib.request.urlopen(request, timeout=8) as response:
            status = response.status
            response_headers = response.headers
            raw = response.read()

    except urllib.error.HTTPError as error:
        status = error.code
        response_headers = error.headers
        raw = error.read()

    except Exception as error:
        return {
            'path': path,
            'expected': expected,
            'pass': False,
            'error': type(error).__name__
        }

    body = raw.decode(errors='replace')

    forbidden = [
        'password_hash',
        'token_hash',
        'internal_secret',
        'llm_api_key',
        'Traceback (most recent call last)'
    ]

    no_store = response_headers.get('Cache-Control') == 'no-store'
    safe = not any(
        item.casefold() in body.casefold()
        for item in forbidden
    )

    return {
        'path': path,
        'expected': expected,
        'status': status,
        'pass': status == expected and safe and no_store,
        'no_store': no_store
    }


checks = [
    probe(args.url, '/api/health', 'GET', 200),
    probe(args.url, '/api/me', 'GET', 401)
]

for game in ['mystery', 'kitchen', 'quiz']:
    checks.append(
        probe(args.url, f'/api/games/{game}/games', 'POST', 401)
    )
    checks.append(
        probe(args.url, f'/api/leaderboard/{game}', 'GET', 401)
    )

print(json.dumps(checks, indent=2))

raise SystemExit(0 if all(item['pass'] for item in checks) else 1)
