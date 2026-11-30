from services.ingest.homoglyph import skeleton


def test_cyrillic_lookalikes_fold_to_latin():
    assert skeleton("\u0455b\u0456") == skeleton("sbi")
