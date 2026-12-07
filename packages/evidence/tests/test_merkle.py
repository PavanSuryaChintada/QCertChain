import hashlib

from evidence.merkle import leaf_hash, merkle_levels, merkle_root


def test_empty_tree_is_hash_of_empty_string():
    assert merkle_root([]) == hashlib.sha256(b"").digest()
    assert merkle_levels([]) == [[hashlib.sha256(b"").digest()]]
