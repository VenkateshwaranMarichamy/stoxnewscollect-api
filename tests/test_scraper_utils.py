from app.scraper.moneycontrol import extract_stock_names, parse_moneycontrol_article


def test_extract_stock_names_returns_non_empty() -> None:
    text = "Larsen & Toubro announced order wins. Bajaj Finance posted strong numbers."
    stocks = extract_stock_names(text)
    assert "Larsen" in " ".join(stocks)


def test_parse_moneycontrol_article_basic() -> None:
    html = """
    <html>
      <head>
        <meta property="og:title" content="Test Headline" />
        <meta property="article:published_time" content="2026-04-30T03:14:00+0530" />
      </head>
      <body>
        <div class="article_content">
          <p>Vedanta reported quarterly earnings and announced expansion plans.</p>
          <p>Larsen and Toubro received a metro rail contract in Hyderabad.</p>
        </div>
      </body>
    </html>
    """
    result = parse_moneycontrol_article("https://www.moneycontrol.com/news/test", html)
    assert result["title"] == "Test Headline"
    assert "Vedanta" in result["content"]
    assert result["source"] == "moneycontrol.com"
