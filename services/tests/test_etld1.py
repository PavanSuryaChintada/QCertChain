from services.ingest.brands import etld1


def test_multi_label_public_suffix():
    assert etld1("login.sbi.co.in") == "sbi.co.in"
    assert etld1("a.b.example.com") == "example.com"


def test_bare_public_suffix_falls_back_to_the_name():
    assert etld1("co.in") == "co.in"
