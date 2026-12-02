"""Outlook .msg parsing: a bad file degrades to a warning, never a crash, and the fields come through intact."""
import base64

import extract_msg
import pytest

from email_parser import msg_parser
from email_parser.msg_parser import parse_msg


class FakeAttachment:
    def __init__(self, data=b"payload", long="invoice.pdf", short="INVOIC~1.PDF", mimetype="application/pdf", boom=False):
        self._data, self.longFilename, self.shortFilename, self.mimetype, self._boom = data, long, short, mimetype, boom

    @property
    def data(self):
        if self._boom:
            raise OSError("stream is corrupt")
        return self._data


class FakeMessage:
    closed = False

    def __init__(self, path=None, **fields):
        self.subject = fields.get("subject", "Quarterly invoice")
        self.sender = fields.get("sender", "Billing Team <billing@example.com>")
        self.to = fields.get("to", "me@example.org")
        self.date = fields.get("date", "2026-11-02 10:30:00")
        self.messageId = fields.get("messageId", "<abc@example.com>")
        self.body = fields.get("body", "Please see the attached invoice.")
        self.htmlBody = fields.get("htmlBody", b"<p>Please see the attached invoice.</p>")
        self.header = fields.get("header", {"Reply-To": "payments@example.net", "X-Mailer": "Outlook"})
        self.attachments = fields.get("attachments", [FakeAttachment()])

    def close(self):
        type(self).closed = True


@pytest.fixture
def fake(monkeypatch):
    def install(**fields):
        FakeMessage.closed = False
        monkeypatch.setattr(extract_msg, "Message", lambda path: FakeMessage(path, **fields))
    return install


def test_the_core_fields_come_through(fake):
    fake()
    parsed = parse_msg("mail.msg")
    assert parsed.source_format == "msg"
    assert parsed.subject == "Quarterly invoice"
    assert parsed.from_display_name == "Billing Team" and parsed.from_email == "billing@example.com"
    assert parsed.to == "me@example.org" and parsed.message_id == "<abc@example.com>"
    assert parsed.reply_to == "payments@example.net"
    assert parsed.all_headers == {"Reply-To": ["payments@example.net"], "X-Mailer": ["Outlook"]}
    assert "invoice" in parsed.body_text and parsed.body_html == "<p>Please see the attached invoice.</p>"
    assert parsed.parse_warnings == []
    assert FakeMessage.closed is True


def test_an_attachment_is_carried_as_base64(fake):
    fake()
    [attachment] = parse_msg("mail.msg").attachments
    assert attachment.filename == "invoice.pdf" and attachment.content_type == "application/pdf"
    assert attachment.size_bytes == 7 and base64.b64decode(attachment.content_bytes_b64) == b"payload"


def test_an_attachment_without_a_long_name_or_type_still_has_both(fake):
    fake(attachments=[FakeAttachment(long=None, short="SHORT.TXT", mimetype=None), FakeAttachment(long=None, short=None)])
    first, second = parse_msg("mail.msg").attachments
    assert first.filename == "SHORT.TXT" and first.content_type == "application/octet-stream"
    assert second.filename == "unknown_filename"


def test_one_unreadable_attachment_does_not_lose_the_others(fake):
    fake(attachments=[FakeAttachment(boom=True), FakeAttachment(data=None, long="empty.bin"), FakeAttachment(long="ok.txt")])
    parsed = parse_msg("mail.msg")
    assert [a.filename for a in parsed.attachments] == ["ok.txt"]
    assert any("Failed to extract attachment" in w for w in parsed.parse_warnings)
    assert any("empty.bin" in w and "no data" in w for w in parsed.parse_warnings)


def test_a_sender_that_is_only_an_address_or_only_a_name(fake):
    fake(sender="plain@example.com")
    parsed = parse_msg("mail.msg")
    assert parsed.from_email == "plain@example.com" and parsed.from_display_name is None
    fake(sender="Just A Name")
    parsed = parse_msg("mail.msg")
    assert parsed.from_email is None and parsed.from_display_name == "Just A Name"


def test_missing_headers_are_reported_not_invented(fake):
    fake(header=None, date=None, htmlBody=None)
    parsed = parse_msg("mail.msg")
    assert parsed.all_headers == {} and parsed.reply_to is None and parsed.date is None
    assert parsed.body_html is None
    assert "Raw header block not available from .msg file" in parsed.parse_warnings


def test_html_given_as_text_is_kept_as_is(fake):
    fake(htmlBody="<b>already text</b>")
    assert parse_msg("mail.msg").body_html == "<b>already text</b>"


def test_personal_data_in_the_subject_and_body_is_masked(fake):
    fake(subject="Card 4111 1111 1111 1111 declined", body="Reach me on card 4111 1111 1111 1111")
    parsed = parse_msg("mail.msg")
    assert "4111 1111 1111 1111" not in parsed.subject and "4111 1111 1111 1111" not in parsed.body_text


def test_a_file_the_library_cannot_open_becomes_a_warning(monkeypatch):
    def refuse(path):
        raise ValueError("not an OLE file")
    monkeypatch.setattr(extract_msg, "Message", refuse)
    parsed = parse_msg("broken.msg")
    assert parsed.source_format == "msg" and parsed.attachments == []
    assert parsed.parse_warnings == ["Failed to open .msg file: not an OLE file"]


def test_the_message_is_closed_even_if_reading_it_fails(fake):
    fake(header=object())          # .items() does not exist: the header block is skipped, not fatal
    parsed = parse_msg("mail.msg")
    assert parsed.all_headers == {} and FakeMessage.closed is True


def test_a_real_non_msg_file_degrades_instead_of_crashing(tmp_path):
    path = tmp_path / "fake.msg"
    path.write_bytes(b"this is not an outlook message at all")
    parsed = msg_parser.parse_msg(str(path))
    assert parsed.parse_warnings and parsed.parse_warnings[0].startswith("Failed to open .msg file")
