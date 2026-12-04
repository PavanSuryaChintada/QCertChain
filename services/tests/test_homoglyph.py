from services.ingest.homoglyph import skeleton


def test_cyrillic_lookalikes_fold_to_latin():
    assert skeleton("\u0455b\u0456") == skeleton("sbi")


def test_digit_substitutions_share_a_skeleton():
    assert skeleton("paypa1") == skeleton("paypal")
    assert skeleton("amaz0n") == skeleton("amazon")


def test_multi_letter_folds():
    assert skeleton("rnicrosoft") == skeleton("microsoft")
    assert skeleton("vvhatsapp") == skeleton("whatsapp")


def test_fullwidth_letters_normalise():
    assert skeleton("\uff33\uff22\uff29") == "sbi"
