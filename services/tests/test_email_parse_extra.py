from services.email.parse import parse_email

RAW = (
    'From: "SBI Alerts" <alerts@sbi-verify.xyz>\r\n'
    "Reply-To: help@other-domain.top\r\n"
    "Authentication-Results: mx.example.com; spf=fail smtp.mailfrom=sbi-verify.xyz; dkim=none; dmarc=fail\r\n"
    "Subject: KYC\r\n\r\n"
    "Update now: https://login.sbi-verify.xyz/kyc\r\n"
)


def test_auth_results_and_sender_domains_are_read():
    p = parse_email(RAW)
    assert p.auth == {"spf": "fail", "dkim": "none", "dmarc": "fail"}
    assert p.from_etld1 == "sbi-verify.xyz" and p.reply_to_etld1 == "other-domain.top"


def test_garbage_input_never_raises():
    p = parse_email("not an email at all")
    assert p.from_addr is None and "From" in p.absent
