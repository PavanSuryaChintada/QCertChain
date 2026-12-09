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


def test_levels_and_root_agree_for_every_size():
    for n in range(1, 10):
        leaves = [leaf_hash(f"f{i}", hashlib.sha256(bytes([i])).digest()) for i in range(n)]
        assert merkle_levels(leaves)[-1] == [merkle_root(leaves)]
