import io
import json
from urllib.error import HTTPError

import pytest

from ops import monthly_telegram_patrol as patrol


@pytest.fixture(autouse=True)
def credentials(monkeypatch):
    monkeypatch.setenv("APIFY_TOKEN", "test-apify-token")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-bot-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "test-chat")


def test_patrol_posts_input_and_reports_ranked_distinct_categories(monkeypatch):
    def row(item, change, region="SABAH", month="2026-10", **fields):
        return {
            "item": item, "item_label": item, "date": f"{month}-01",
            "region": region, "mom_change_pct": change, **fields,
        }

    rows = [
        row("Busduct", -8, "SARAWAK", revision_detected=True, previous_published_value=100, index_value=98),
        row("Busduct", 7), row("Pump", 5), row("Chiller", -4), row("Cable", 2),
        row("Generator", None), row("Older", 999, month="2026-09"),
    ]
    outgoing = []

    def respond(request, *, timeout):
        payload = json.loads(request.data)
        if request.full_url == patrol.APIFY_URL:
            assert request.get_method() == "POST"
            assert request.get_header("Authorization") == "Bearer test-apify-token"
            assert timeout > 300
            assert payload == {
                "run_mode": "latest", "geography": "all", "items": [], "include_metrics": True,
                "detect_revisions": True, "snapshotStoreName": "me-material-cost-canary",
            }
            return io.BytesIO(json.dumps(rows).encode())
        assert request.full_url == "https://api.telegram.org/bottest-bot-token/sendMessage"
        assert payload["chat_id"] == "test-chat"
        outgoing.append(payload["text"])
        return io.BytesIO(b'{"ok":true}')

    monkeypatch.setattr(patrol, "urlopen", respond)
    assert patrol.main() == 0
    message, = outgoing
    assert "Latest data month: 2026-10" in message
    assert "Records returned: 7" in message
    assert "Revisions detected: 1" in message
    assert "1. Busduct (SARAWAK) -8.00%" in message
    assert "2. Pump (SABAH) +5.00%" in message
    assert "3. Chiller (SABAH) -4.00%" in message
    assert "100 → 98" in message
    assert "Older" not in message


@pytest.mark.parametrize("apify_failure", ["empty", "http-error"])
def test_patrol_alerts_on_failure_without_exposing_credentials(monkeypatch, capsys, apify_failure):
    sent = []

    def respond(url, payload, **kwargs):
        if url == patrol.APIFY_URL:
            if apify_failure == "empty":
                return []
            raise HTTPError(url, 503, "test-apify-token", None, None)
        sent.append(payload["text"])
        return {"ok": True}

    monkeypatch.setattr(patrol, "post_json", respond)
    assert patrol.main() == 1
    message, = sent
    assert "patrol alert" in message
    assert ("zero records" if apify_failure == "empty" else "HTTP 503") in message
    assert "test-apify-token" not in message + capsys.readouterr().out


def test_patrol_chunks_long_reports_and_redacts_tokens(monkeypatch):
    sent = []
    monkeypatch.setattr(patrol, "send_message", lambda message, *_: sent.append(message))
    lines = [f"Revision {n} " + "设备" * 70 for n in range(40)]
    lines.append("test-bot-token test-apify-token")
    patrol.send_report(lines, "test-bot-token", "test-chat", "test-apify-token")
    assert len(sent) > 1
    assert all(len(message) <= 1800 for message in sent)
    report = "".join(sent)
    assert all(line in report for line in lines[:-1])
    assert "test-bot-token" not in report and "test-apify-token" not in report
