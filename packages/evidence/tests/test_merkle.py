import hashlib

from evidence.merkle import leaf_hash, merkle_levels, merkle_root


def test_empty_tree_is_hash_of_empty_string():
    assert merkle_root([]) == hashlib.sha256(b"").digest()
    assert merkle_levels([]) == [[hashlib.sha256(b"").digest()]]


def test_leaf_binds_the_artifact_name():
    c = hashlib.sha256(b"same bytes").digest()
    assert leaf_hash("a.html", c) != leaf_hash("b.html", c)


def test_single_leaf_is_its_own_root():
    leaf = leaf_hash("a.html", hashlib.sha256(b"x").digest())
    assert merkle_root([leaf]) == leaf
