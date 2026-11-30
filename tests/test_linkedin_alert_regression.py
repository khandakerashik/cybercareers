"""Alert regression cases for the two reported missing LinkedIn vacancies.

Only public titles, employers and posting IDs are reused; all email structure
and surrounding metadata below are synthetic. No network access is required.
"""
import email
import email.policy
from html import escape

import pytest

from collector import email_alerts as alerts


REPORTED_JOBS = (
    {
        'title': 'Senior Cybersecurity Engineer',
        'company': 'US-Bangla Airlines Ltd.',
        'location': 'Dhaka, Bangladesh',
        'id': '4496065445',
        'url': 'https://bd.linkedin.com/jobs/view/senior-cybersecurity-engineer-at-us-bangla-airlines-ltd-4496065445',
    },
    {
        'title': 'Data Protection and Cybersecurity Expert',
        'company': 'Riseup Labs',
        'location': 'Uttara, Dhaka, Bangladesh',
        'id': '4492400619',
        'url': 'https://bd.linkedin.com/jobs/view/data-protection-and-cybersecurity-expert-at-riseup-labs-4492400619',
    },
)


def test_plain_text_alert_keeps_both_reported_jobs_and_their_metadata():
    blocks = ['\n'.join((job['title'], job['company'], job['location'],
                         job['url'] + '?position=9&trackingId=example'))
              for job in REPORTED_JOBS]
    msg = email.message_from_string(
        'From: jobs-noreply@linkedin.com\n'
        'Content-Type: text/plain; charset=utf-8\n\n' + '\n\n'.join(blocks),
        policy=email.policy.default,
    )
    rows = alerts.parse_alert_email(alerts._html_of(msg), received='2026-11-30')
    jobs = alerts.rows_to_jobs(rows, [])

    assert len(rows) == len(jobs) == 2
    for actual, expected in zip(jobs, REPORTED_JOBS):
        assert actual['title'] == expected['title']
        assert actual['company'] == expected['company']
        assert actual['location'] == expected['location']
        assert actual['region'] == 'Bangladesh'
        assert actual['source_url'] == f"https://www.linkedin.com/jobs/view/{expected['id']}/"


@pytest.mark.parametrize('reported', REPORTED_JOBS, ids=('engineer', 'expert'))
def test_generic_view_job_link_recovers_title_without_neighbour_metadata(reported):
    body = f'''<table>
      <tr><td><div>{escape(reported['title'])}</div>
        <div>{escape(reported['company'])}</div>
        <div>{escape(reported['location'])}</div>
        <a href="{escape(reported['url'], quote=True)}">View job</a></td></tr>
      <tr><td><div>Cloud Security Expert</div><div>Example Overseas Ltd.</div>
        <div>Toronto, Canada</div>
        <a href="https://www.linkedin.com/jobs/view/9999999999/">View job</a></td></tr>
    </table>'''
    rows = alerts.parse_alert_email(body)
    jobs = alerts.rows_to_jobs(rows, [])

    assert len(jobs) == 1
    assert jobs[0]['title'] == reported['title']
    assert jobs[0]['company'] == reported['company']
    assert jobs[0]['location'] == reported['location']
    assert 'Example Overseas' not in jobs[0]['description']
    assert 'Toronto' not in jobs[0]['description']


@pytest.mark.parametrize('title', (
    'How to become a Cybersecurity Expert',
    'Cybersecurity Expert Conference',
    'Physical Security Expert',
))
def test_expert_title_recovery_does_not_admit_non_jobs(title):
    body = f'''<div><p>{escape(title)}</p><p>Example Organization</p>
      <p>Dhaka, Bangladesh</p>
      <a href="https://www.linkedin.com/jobs/view/9999999999/">View job</a></div>'''
    assert alerts.rows_to_jobs(alerts.parse_alert_email(body), []) == []


def _install_expert_mailbox(monkeypatch, uids):
    """A read-only mailbox whose old alerts all contain the reported Expert role."""
    monkeypatch.setenv('ALERT_IMAP_HOST', 'imap.example.test')
    monkeypatch.setenv('ALERT_IMAP_USER', 'owner@example.test')
    monkeypatch.setenv('ALERT_IMAP_PASSWORD', 'test-password')
    monkeypatch.setenv('ALERT_IMAP_FOLDER', 'INBOX')
    job = REPORTED_JOBS[1]
    message = ('From: jobs-noreply@linkedin.com\n'
               'Date: Fri, 27 Nov 2026 10:00:00 +0000\n'
               'Content-Type: text/plain; charset=utf-8\n\n' +
               '\n'.join((job['title'], job['company'], job['location'], job['url']))).encode()
    fetched = []

    class Mailbox:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def login(self, *args): pass
        def select(self, folder, *, readonly):
            assert folder == '"INBOX"' and readonly is True
            return 'OK', [str(len(uids)).encode()]
        def response(self, name): return name, [b'500']
        def uid(self, command, *args):
            if command == 'search':
                assert args[1] == 'SINCE'
                return 'OK', [' '.join(uids).encode()]
            assert command == 'fetch' and args[1] == '(BODY.PEEK[])'
            fetched.append(args[0])
            return 'OK', [(b'1', message)]

    monkeypatch.setattr(alerts.imaplib, 'IMAP4_SSL', lambda *args, **kwargs: Mailbox())
    state = {'alert_mailbox': {
        'scope': "imap.example.test|owner@example.test|INBOX|b'500'",
        'processed_uids': list(uids),
        'selection_turn': 0,
    }}
    return state, fetched


def test_parser_upgrade_replays_previously_dropped_expert_alert_once(monkeypatch):
    state, fetched = _install_expert_mailbox(monkeypatch, ['10'])
    jobs, outcomes = alerts.collect_email_alerts([], state=state)

    assert len(jobs) == 1
    assert jobs[0]['title'] == REPORTED_JOBS[1]['title']
    assert jobs[0]['source_url'] == 'https://www.linkedin.com/jobs/view/4492400619/'
    assert jobs[0]['alert_received_at'] == jobs[0]['last_seen_at'] == jobs[0]['last_observed_at'] == '2026-11-27'
    assert jobs[0]['posted_at'] == ''
    assert outcomes[0]['messages_read'] == 1
    assert state['alert_mailbox']['parser_version'] == alerts.ALERT_PARSER_VERSION
    assert state['alert_mailbox']['processed_uids'] == ['10']

    jobs, outcomes = alerts.collect_email_alerts([], state=state)
    assert jobs == [] and outcomes[0]['messages_read'] == 0
    assert fetched == [b'10']


def test_parser_upgrade_replay_respects_message_budget_and_drains_backlog(monkeypatch):
    state, fetched = _install_expert_mailbox(monkeypatch, ['1', '2', '3'])
    monkeypatch.setenv('ALERT_MAX_MESSAGES', '1')

    for remaining in (2, 1, 0):
        jobs, outcomes = alerts.collect_email_alerts([], state=state)
        assert len(jobs) == 1
        assert outcomes[0]['messages_read'] == 1
        assert outcomes[0]['remaining_messages'] == remaining
    jobs, outcomes = alerts.collect_email_alerts([], state=state)
    assert jobs == [] and outcomes[0]['messages_read'] == 0
    assert fetched == [b'3', b'1', b'2']
    assert state['alert_mailbox']['processed_uids'] == ['1', '2', '3']
