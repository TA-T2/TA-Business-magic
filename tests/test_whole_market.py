from src.crawl.whole_market_scraper import _number


def test_market_number_normalization():
    assert _number("15.7") == 15.7
    assert _number(None) == 0
    assert _number("not-a-number") == 0
