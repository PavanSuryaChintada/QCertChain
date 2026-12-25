"""The copy check: a page carrying most of the brand's real page's text is a copy; a redesign is not."""
import asyncio

from services.enrich import clone
from services.ingest.brands import Brand

REAL = "<html><body><script>x()</script>" + " ".join(f"<p>career opening number {i} apply before the deadline</p>"
                                                      for i in range(30)) + "</body></html>"


def _brand():
    return Brand(name="Aditya University", tokens=("adityauniversity",), legit_domains=("adityauniversity.in", "aditya.ac.in"), sector="other")


def test_references_map_the_subdomain_onto_the_brands_real_domains():
    b = _brand()
    assert clone.reference_hosts("careers.adityauniversty.in", b) == [
        "careers.adityauniversity.in", "careers.aditya.ac.in", "adityauniversity.in", "www.adityauniversity.in"]
    assert clone.reference_hosts("www.adityauniversty.in", b)[:2] == ["adityauniversity.in", "www.adityauniversity.in"]


def test_a_copy_scores_high_a_redesign_low_and_a_tiny_page_proves_nothing():
    ref = clone.Reference("https://careers.adityauniversity.in/", clone.phrases(REAL), None)
    banner = "<div>Phishing awareness demonstration: not the official site</div>"
    assert clone.best_copy(REAL.replace("<body>", "<body>" + banner), [ref])[1] >= clone.STRONG_SHARE
    redesign = "<p>" + " ".join(f"jobs at our campus team role {i}" for i in range(40)) + "</p>"
    assert clone.best_copy(redesign, [ref])[1] < clone.MODERATE_SHARE
    tiny = clone.Reference("https://x/", clone.phrases("<p>one two three four five</p>"), None)
    assert clone.best_copy(REAL, [tiny]) is None


def test_the_brands_own_domain_is_never_compared_and_references_are_cached():
    calls = []

    async def fetcher(h):
        calls.append(h)
        return None

    b = _brand()
    assert asyncio.run(clone.references("careers.adityauniversity.in", b, fetcher)) == []
    clone._cache.clear()
    asyncio.run(clone.references("careers.adityauniversty.in", b, fetcher))
    n = len(calls)
    asyncio.run(clone.references("careers.adityauniversty.in", b, fetcher))
    assert n == 4 and len(calls) == n  # the failures are cached too
