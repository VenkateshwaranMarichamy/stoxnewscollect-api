import logging
import json
import re
from datetime import datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings

logger = logging.getLogger(__name__)

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


class ScrapeError(Exception):
    pass


def parse_moneycontrol_article(url: str, html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")

    title = _extract_title(soup)
    published_date = _extract_published_date(soup)
    source = urlparse(url).netloc.replace("www.", "")
    raw_text = soup.get_text("\n", strip=True)
    content = _extract_content(soup)

    if not title or not content:
        fallback_title, fallback_date, fallback_content = _extract_from_plaintext_dump(html)
        title = title or fallback_title
        published_date = published_date or fallback_date
        content = content or fallback_content

    if not title or not content:
        raise ScrapeError("Unable to parse title or content from page.")

    structured_sections = _extract_section_stock_map(raw_text)
    if structured_sections:
        extracted_stocks = sorted(
            {stock for section in structured_sections.values() for stock in section.keys()}
        )
        content = json.dumps(structured_sections, ensure_ascii=False)
    else:
        # Fallback to prior text extraction route if section mapping fails.
        content = _extract_content(soup)
        if not content:
            _, _, content = _extract_from_plaintext_dump(html)
        extracted_stocks = extract_stock_names(title=title, content=content)

    return {
        "url": url,
        "source": source,
        "title": title,
        "published_date": published_date,
        "content": content,
        "raw_html": html,
        "extracted_stocks": extracted_stocks,
    }


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8), reraise=True)
def fetch_moneycontrol_article(url: str, timeout: int = 20) -> dict:
    logger.info("Fetching Moneycontrol article: %s", url)
    with requests.Session() as session:
        # In many corp/home setups, inherited HTTPS proxy blocks this URL with 403 tunnel errors.
        # trust_env=False ensures this scraper can run directly unless explicitly enabled.
        session.trust_env = settings.use_system_proxy
        response = session.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
    response.raise_for_status()
    return parse_moneycontrol_article(url, response.text)


def _extract_title(soup: BeautifulSoup) -> str:
    selectors = [
        "h1.article_title",
        "h1",
        'meta[property="og:title"]',
        "title",
    ]
    for selector in selectors:
        node = soup.select_one(selector)
        if node:
            if node.name == "meta":
                value = node.get("content", "").strip()
            else:
                value = node.get_text(" ", strip=True)
            if value:
                return value
    return ""


def _extract_published_date(soup: BeautifulSoup) -> datetime | None:
    meta_candidates = [
        ('meta[property="article:published_time"]', "content"),
        ('meta[name="publish-date"]', "content"),
        ('meta[itemprop="datePublished"]', "content"),
    ]
    for selector, attr in meta_candidates:
        node = soup.select_one(selector)
        if node and node.get(attr):
            dt = _parse_datetime(node.get(attr, ""))
            if dt:
                return dt

    text_candidates = [
        "div.article_schedule",
        "span.article_schedule",
        "p.article_schedule",
    ]
    for selector in text_candidates:
        node = soup.select_one(selector)
        if node:
            dt = _parse_datetime(node.get_text(" ", strip=True))
            if dt:
                return dt
    return None


def _extract_content(soup: BeautifulSoup) -> str:
    selectors = [
        "div.article_content",
        "div.content_wrapper",
        "div#contentdata",
        "article",
    ]
    blocks: list[str] = []
    for selector in selectors:
        container = soup.select_one(selector)
        if not container:
            continue
        paragraphs = [p.get_text(" ", strip=True) for p in container.select("p")]
        if paragraphs:
            blocks = paragraphs
            break
        text = container.get_text("\n", strip=True)
        if text:
            blocks = [line.strip() for line in text.splitlines() if line.strip()]
            break

    if not blocks:
        fallback = soup.get_text("\n", strip=True)
        blocks = [line.strip() for line in fallback.splitlines() if line.strip()]

    focused = _focus_sections(blocks)
    cleaned = [line for line in focused if len(line) > 25]
    return "\n".join(cleaned[:300]).strip()


def _parse_datetime(value: str) -> datetime | None:
    value = value.strip()
    if not value:
        return None
    for fmt in (
        "%B %d, %Y / %H:%M IST",
        "%b %d, %Y %I:%M %p",
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%d %H:%M:%S",
    ):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    try:
        return parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None


def _extract_from_plaintext_dump(text: str) -> tuple[str, datetime | None, str]:
    title = ""
    published_date: datetime | None = None

    title_match = re.search(r"^Title:\s*(.+)$", text, flags=re.MULTILINE)
    if title_match:
        title = title_match.group(1).strip()

    date_match = re.search(r"^first published:\s*(.+)$", text, flags=re.MULTILINE | re.IGNORECASE)
    if date_match:
        published_date = _parse_datetime(date_match.group(1).strip())

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    content_lines: list[str] = []
    for line in lines:
        if line.lower().startswith(("source url:", "title:", "select language")):
            continue
        content_lines.append(line)

    focused_lines = _focus_sections(content_lines)
    cleaned_lines = [line for line in focused_lines if len(line) > 25]
    content = "\n".join(cleaned_lines[:300]).strip()
    return title, published_date, content


def _extract_section_stock_map(full_text: str) -> dict[str, dict[str, str]]:
    lines = [line.strip() for line in full_text.splitlines() if line.strip()]
    if not lines:
        return {}

    stop_markers = (
        "sme listing",
        "stocks trade ex-dividend",
        "stocks trade ex-date for income distribution",
        "stock trades ex-date for consolidation of shares",
        "stock trades ex-date for rights",
        "stock trades ex-date for spin off",
        "related stories",
        "advisory alert",
        "trending news",
        "subscribe to",
    )

    normalized_lines = [re.sub(r"[^a-z0-9\s&-]", "", line.lower()).strip() for line in lines]

    stocks_to_watch_idx = -1
    bulk_deals_idx = -1
    for i, norm in enumerate(normalized_lines):
        if norm.startswith("stocks to watch"):
            stocks_to_watch_idx = i
        if norm == "bulk deals":
            bulk_deals_idx = i

    section_ranges: list[tuple[str, int, int]] = []
    if stocks_to_watch_idx >= 0:
        section_ranges.append(("stocks_to_watch", stocks_to_watch_idx + 1, len(lines)))
    if bulk_deals_idx >= 0:
        section_ranges.append(("bulk_deals", bulk_deals_idx + 1, len(lines)))
    if not section_ranges:
        return {}

    section_ranges = sorted(section_ranges, key=lambda x: x[1])
    fixed_ranges: list[tuple[str, int, int]] = []
    for i, (name, start, _) in enumerate(section_ranges):
        end = section_ranges[i + 1][1] - 1 if i + 1 < len(section_ranges) else len(lines)
        fixed_ranges.append((name, start, end))

    section_data: dict[str, dict[str, list[str]]] = {"stocks_to_watch": {}, "bulk_deals": {}}
    for section_name, start, end in fixed_ranges:
        current_stock: str | None = None
        for idx in range(start, end):
            line = lines[idx]
            norm = normalized_lines[idx]
            if any(norm.startswith(marker) for marker in stop_markers):
                break

            stock_candidate = _extract_stock_heading_candidate(line)
            if stock_candidate:
                current_stock = stock_candidate
                section_data[section_name].setdefault(current_stock, [])
                continue

            if current_stock and len(line) > 25:
                section_data[section_name][current_stock].append(line)

    result: dict[str, dict[str, str]] = {}
    for section_name, stocks in section_data.items():
        section_result: dict[str, str] = {}
        for stock_name, snippets in stocks.items():
            joined = " ".join(snippets).strip()
            if joined:
                section_result[stock_name] = joined
        if section_result:
            result[section_name] = section_result
    return result


def _extract_stock_heading_candidate(line: str) -> str | None:
    heading = line.strip()
    markdown_match = re.match(r"^\*\*([^*]+)\*\*$", heading)
    if markdown_match:
        heading = markdown_match.group(1).strip()

    heading = re.sub(r"^[#*\-\d\.\)\s]+", "", heading).strip()
    heading = heading.replace("\\", "").strip()
    if not heading or len(heading) < 3 or len(heading) > 80:
        return None

    lowered = heading.lower()
    bad_terms = {
        "stocks to watch",
        "bulk deals",
        "results today",
        "quarterly earnings",
        "related stories",
        "trending stocks",
        "follow us on",
        "moneycontrol news",
        "snapshot ai",
        "add to watchlist×",
        "powered by",
    }
    if lowered in bad_terms:
        return None
    if any(char.isdigit() for char in heading):
        return None
    if "." in heading:
        return None

    words = heading.split()
    title_like = sum(1 for w in words if w[:1].isupper())
    if title_like < 1:
        return None
    return heading


def _focus_sections(lines: list[str]) -> list[str]:
    """
    Keep only article text under target sections to reduce navigation/newsfeed noise.
    """
    if not lines:
        return lines

    start_markers = ("stocks to watch", "bulk deals")
    stop_markers = {
        "sme listing",
        "stocks trade ex-dividend",
        "stocks trade ex-date for income distribution",
        "stock trades ex-date for consolidation of shares",
        "stock trades ex-date for rights",
        "stock trades ex-date for spin off",
        "related stories",
        "advisory alert",
        "trending news",
        "subscribe to",
    }

    cleaned_lines = [line.strip() for line in lines if line.strip()]
    normalized_lines = [re.sub(r"[^a-z0-9\s&-]", "", line.lower()).strip() for line in cleaned_lines]

    def _find_last_index(marker: str) -> int:
        idx = -1
        for i, norm in enumerate(normalized_lines):
            if marker in norm:
                idx = i
        return idx

    section_starts = sorted(
        [i for i in (_find_last_index(start_markers[0]), _find_last_index(start_markers[1])) if i >= 0]
    )
    if not section_starts:
        return lines

    focused: list[str] = []
    for pos, start_idx in enumerate(section_starts):
        next_start = section_starts[pos + 1] if pos + 1 < len(section_starts) else len(cleaned_lines)
        for i in range(start_idx + 1, next_start):
            norm = normalized_lines[i]
            if any(norm.startswith(marker) for marker in stop_markers):
                break
            focused.append(cleaned_lines[i])

    focused = [line for line in focused if len(line) >= 20]

    # Fallback: if section markers were not found, keep original cleaned content.
    if not focused:
        return lines
    return focused


def extract_stock_names(title: str, content: str) -> list[str]:
    stop_words = {
        "NSE",
        "BSE",
        "IST",
        "IPO",
        "Q1",
        "Q2",
        "Q3",
        "Q4",
        "Stocks to Watch",
        "Bulk Deals",
        "Results Today",
        "Quarterly Earnings",
    }

    found: set[str] = set()

    # 1) Prefer markdown-style company headings from focused sections.
    heading_matches = re.findall(r"\*\*([^*]+)\*\*", content)
    for match in heading_matches:
        name = " ".join(match.split()).strip(":- ")
        if _is_probable_company(name, stop_words):
            found.add(name)

    # 2) Parse company names listed in title after colon.
    if ":" in title:
        title_tail = title.split(":", 1)[1]
        title_tail = re.sub(r"\bin focus on\b.*$", "", title_tail, flags=re.IGNORECASE)
        for part in title_tail.split(","):
            name = " ".join(part.replace(" and ", " & ").split()).strip()
            if _is_probable_company(name, stop_words):
                found.add(name)

    # 3) Fallback regex for proper noun sequences (conservative).
    if not found:
        company_pattern = re.compile(r"\b[A-Z][A-Za-z&.\-]*(?:\s+[A-Z][A-Za-z&.\-]*){0,4}\b")
        for match in company_pattern.findall(content):
            name = " ".join(match.split()).strip(":- ")
            if _is_probable_company(name, stop_words):
                found.add(name)

    return sorted(found)[:60]


def _is_probable_company(name: str, stop_words: set[str]) -> bool:
    if len(name) < 3:
        return False
    if name in stop_words:
        return False
    if any(char.isdigit() for char in name):
        return False
    if name.upper() == name and len(name) <= 4:
        return False
    bad_prefixes = ("The ", "Profit ", "Revenue ", "Loss ", "Net ")
    if name.startswith(bad_prefixes):
        return False
    return True
