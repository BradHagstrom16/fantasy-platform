"""Sentry error tracking: off without a DSN, and never sends member data.

utils/observability.py::init_sentry runs from create_app. A blank SENTRY_DSN
(dev, the suite, production until the DSN is set) must leave Sentry
uninitialized; with a DSN, the privacy options are locked here.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

import requests
import sentry_sdk
from flask import Flask
from sentry_sdk.transport import Transport

from utils.observability import init_sentry, scrub_breadcrumb, scrub_event


def _app(dsn):
    app = Flask(__name__)
    app.config['SENTRY_DSN'] = dsn
    return app


def test_blank_dsn_never_initializes_sentry():
    with patch('utils.observability.sentry_sdk.init') as init:
        init_sentry(_app(''), 'production')
    init.assert_not_called()


def test_dsn_initializes_with_the_privacy_options(monkeypatch):
    monkeypatch.setenv('ASSET_VERSION', 'abc1234')
    with patch('utils.observability.sentry_sdk.init') as init:
        init_sentry(_app('https://key@o0.ingest.example.invalid/1'), 'production')

    init.assert_called_once()
    kwargs = init.call_args.kwargs
    assert kwargs['dsn'] == 'https://key@o0.ingest.example.invalid/1'
    assert kwargs['environment'] == 'production'
    assert kwargs['release'] == 'abc1234'
    assert kwargs['send_default_pii'] is False
    assert kwargs['max_request_body_size'] == 'never'
    assert kwargs['traces_sample_rate'] == 0
    assert kwargs['include_local_variables'] is False
    assert kwargs['before_send'] is scrub_event
    assert kwargs['before_breadcrumb'] is scrub_breadcrumb


def test_an_outgoing_request_leaves_only_its_host_in_an_event():
    """The SDK records every outgoing request as a breadcrumb, so a later,
    unrelated error would ship The Odds API key (query string) or a member's
    push endpoint (path). Runs the real SDK against a local server, so an SDK
    upgrade that moves the URL somewhere new fails here."""
    sent = []

    class _Capture(Transport):
        def capture_envelope(self, envelope):
            sent.append(envelope.get_event())

    class _Ok(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(('127.0.0.1', 0), _Ok)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    real_init = sentry_sdk.init
    try:
        with patch('utils.observability.sentry_sdk.init',
                   side_effect=lambda **kw: real_init(transport=_Capture, **kw)):
            init_sentry(_app('https://key@o0.ingest.example.invalid/1'), 'testing')
        with sentry_sdk.isolation_scope():
            host = f'http://127.0.0.1:{server.server_port}'
            requests.get(f'{host}/push/PATHTOKEN',
                         params={'apiKey': 'FAKEKEY'}, timeout=5)
            sentry_sdk.capture_exception(ValueError('unrelated'))
    finally:
        real_init(dsn='')            # off again ('' also beats a SENTRY_DSN env var)
        server.shutdown()
        server.server_close()

    event, = sent
    crumb, = [c for c in event['breadcrumbs']['values']
              if c['category'] == 'httplib']
    assert crumb['data']['url'] == host
    assert crumb['data']['http.response.status_code'] == 200
    assert 'FAKEKEY' not in json.dumps(event, default=str)
    assert 'PATHTOKEN' not in json.dumps(event, default=str)


def test_other_breadcrumbs_pass_through():
    crumb = {'category': 'utils.odds_api', 'message': 'Odds API credits: 42'}
    assert scrub_breadcrumb(dict(crumb), {}) == crumb


def test_scrub_drops_the_query_string_and_referer_and_redacts_reset_tokens():
    event = {'request': {
        'url': 'https://cccfantasy.com/reset-password/IjEyMw.abc-DEF_1',
        'query_string': 'next=/docket/sheets&q=alice@example.com',
        'headers': {'Referer': 'https://cccfantasy.com/reset-password/IjEyMw.abc',
                    'User-Agent': 'x'},
    }}
    request = scrub_event(event, {})['request']
    assert request['url'] == 'https://cccfantasy.com/reset-password/[redacted]'
    assert 'query_string' not in request
    assert request['headers'] == {'User-Agent': 'x'}


def test_scrub_leaves_an_event_without_a_request_alone():
    event = {'exception': {'values': []}}
    assert scrub_event(event, {}) == {'exception': {'values': []}}


def test_the_testing_app_runs_without_sentry(app):
    assert app.config['SENTRY_DSN'] == ''
