from services.ingest.brands import etld1


def test_multi_label_public_suffix():
    assert etld1("login.sbi.co.in") == "sbi.co.in"
    assert etld1("a.b.example.com") == "example.com"
