import responses

from tournament_pipeline.search import (
    DuckDuckGoSearchClient,
    SearchResult,
    _unwrap_ddg_redirect,
    infer_sport,
    infer_sport_from_name,
)


def test_infer_sport_from_name_matches_keyword():
    assert infer_sport_from_name("World Cup Skateboarding Park Doha 2025") == "skateboarding"
    assert infer_sport_from_name("BMX Freestyle World Championships") == "bmx"


def test_infer_sport_from_name_no_match():
    assert infer_sport_from_name("Some Random Event Name") is None


def test_infer_sport_falls_back_to_search_results():
    result = infer_sport(
        "Some Random Event Name",
        search_results=[SearchResult(title="2025 Roller Sports World Championships", url="https://x", snippet="")],
    )
    assert result.sport == "roller sports"
    assert result.confidence == "search"


def test_infer_sport_none_when_nothing_matches():
    result = infer_sport("Some Random Event Name", search_results=[])
    assert result.sport is None
    assert result.confidence == "none"


def test_unwrap_ddg_redirect():
    wrapped = "//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fresults&rut=abc"
    assert _unwrap_ddg_redirect(wrapped) == "https://example.com/results"


def test_unwrap_ddg_redirect_passthrough_for_direct_links():
    assert _unwrap_ddg_redirect("https://example.com/results") == "https://example.com/results"


@responses.activate
def test_duckduckgo_search_client_parses_results():
    html = """
    <div class="result">
      <a class="result__a" href="https://example.com/a">Result A</a>
      <a class="result__snippet">Snippet A</a>
    </div>
    <div class="result">
      <a class="result__a" href="https://example.com/b">Result B</a>
      <a class="result__snippet">Snippet B</a>
    </div>
    """
    responses.add(responses.POST, DuckDuckGoSearchClient.ENDPOINT, body=html, status=200)

    client = DuckDuckGoSearchClient()
    results = client.search("some query", max_results=5)

    assert [r.url for r in results] == ["https://example.com/a", "https://example.com/b"]
    assert results[0].title == "Result A"


@responses.activate
def test_duckduckgo_search_client_returns_empty_on_request_failure():
    responses.add(responses.POST, DuckDuckGoSearchClient.ENDPOINT, body="boom", status=503)

    client = DuckDuckGoSearchClient()
    assert client.search("some query") == []
