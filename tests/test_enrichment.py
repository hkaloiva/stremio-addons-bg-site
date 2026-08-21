import responses

from tournament_pipeline.config import EnrichmentSettings
from tournament_pipeline.enrichment import (
    EnrichmentResult,
    WhoRankedClient,
    WikipediaEnrichmentClient,
    enrich_name,
)

SETTINGS = EnrichmentSettings(whoranked_base_url="https://whoranked.example.test", request_timeout=5)


@responses.activate
def test_whoranked_client_finds_and_parses_profile():
    responses.add(
        responses.GET,
        "https://whoranked.example.test/search",
        body='<a class="search-result" href="/athlete/alice">Alice</a>',
        status=200,
    )
    responses.add(
        responses.GET,
        "https://whoranked.example.test/athlete/alice",
        body="""
        <div>
          <span>Date of birth</span><span>1 Jan 2000</span>
          <span>Nationality</span><span>Brazil</span>
        </div>
        """,
        status=200,
    )

    client = WhoRankedClient(settings=SETTINGS)
    result = client.lookup("Alice")

    assert result.found is True
    assert result.dob == "1 Jan 2000"
    assert result.nationality == "Brazil"


@responses.activate
def test_whoranked_client_handles_no_profile_found():
    responses.add(responses.GET, "https://whoranked.example.test/search", body="<div>no results</div>", status=200)

    client = WhoRankedClient(settings=SETTINGS)
    result = client.lookup("Nobody")

    assert result.found is False
    assert result.notes == "no matching profile found"


@responses.activate
def test_wikipedia_enrichment_client_parses_infobox():
    responses.add(
        responses.GET,
        WikipediaEnrichmentClient.API_URL,
        json=["Alice", ["Alice Athlete"], [""], ["https://en.wikipedia.org/wiki/Alice_Athlete"]],
        status=200,
    )
    responses.add(
        responses.GET,
        "https://en.wikipedia.org/wiki/Alice_Athlete",
        body="""
        <table class="infobox">
          <tr><th>Born</th><td>1 January 2000</td></tr>
          <tr><th>Country</th><td>Brazil</td></tr>
        </table>
        """,
        status=200,
    )

    client = WikipediaEnrichmentClient(settings=SETTINGS)
    result = client.lookup("Alice")

    assert result.found is True
    assert result.dob == "1 January 2000"
    assert result.nationality == "Brazil"


def test_enrich_name_uses_whoranked_result_when_found():
    class StubWhoRanked:
        def lookup(self, name, sport=None, nationality_hint=None):
            return EnrichmentResult(name=name, found=True, dob="2000-01-01")

    class StubWikipedia:
        def lookup(self, name, sport=None):
            raise AssertionError("should not be called when whoranked succeeds")

    result = enrich_name("Alice", whoranked_client=StubWhoRanked(), wikipedia_client=StubWikipedia())
    assert result.found is True
    assert result.dob == "2000-01-01"


def test_enrich_name_falls_back_to_wikipedia_when_whoranked_misses():
    class StubWhoRanked:
        def lookup(self, name, sport=None, nationality_hint=None):
            return EnrichmentResult(name=name, found=False, notes="no matching profile found")

    class StubWikipedia:
        def lookup(self, name, sport=None):
            return EnrichmentResult(name=name, found=True, nationality="Brazil")

    result = enrich_name("Alice", whoranked_client=StubWhoRanked(), wikipedia_client=StubWikipedia())
    assert result.found is True
    assert result.nationality == "Brazil"
    assert "wikipedia fallback" in result.notes


def test_enrich_name_never_fabricates_when_both_sources_miss():
    class StubWhoRanked:
        def lookup(self, name, sport=None, nationality_hint=None):
            return EnrichmentResult(name=name, found=False, notes="not found")

    class StubWikipedia:
        def lookup(self, name, sport=None):
            return EnrichmentResult(name=name, found=False, notes="not found")

    result = enrich_name("Nobody", whoranked_client=StubWhoRanked(), wikipedia_client=StubWikipedia())
    assert result.found is False
    assert result.dob is None
    assert result.nationality is None
