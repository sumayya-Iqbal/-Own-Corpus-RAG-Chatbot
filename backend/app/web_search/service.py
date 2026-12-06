
"""Tavily web search service.

Searches the public web and returns structured source information.
Web content is untrusted data and must never be treated as instructions.
"""

import logging
import time

import requests

from app.config.settings import settings

logger = logging.getLogger(__name__)

TAVILY_SEARCH_URL = "https://api.tavily.com/search"
REQUEST_TIMEOUT = 20


def get_preferred_domains(query: str) -> list[str]:
    """Return official domains for recognized technology queries."""

    normalized_query = query.lower()

    if "python" in normalized_query and any(
        word in normalized_query
        for word in ("latest", "release", "stable", "version")
    ):
        return ["python.org"]

    if "fastapi" in normalized_query:
        return ["fastapi.tiangolo.com"]

    if "postgresql" in normalized_query or "postgres" in normalized_query:
        return ["postgresql.org"]

    return []


def search_web(
    query: str,
    max_results: int = 5,
    search_depth: str = "basic",
    topic: str = "general",
) -> dict:
    """Search the web using Tavily and return structured results."""

    query = " ".join(query.split())

    if not query:
        raise ValueError("Search query cannot be empty.")

    if len(query) > 400:
        raise ValueError("Search query cannot exceed 400 characters.")

    if not 1 <= max_results <= 10:
        raise ValueError("max_results must be between 1 and 10.")

    if search_depth not in {"basic", "advanced", "fast"}:
        raise ValueError("Invalid search_depth.")

    if topic not in {"general", "news", "finance"}:
        raise ValueError("Invalid search topic.")

    if not settings.TAVILY_API_KEY:
        raise RuntimeError("Tavily API key is not configured.")

    preferred_domains = get_preferred_domains(query)

    # Improve the query for Python release searches.
    if preferred_domains == ["python.org"]:
        query = (
            "latest stable Python 3 release version release date "
            "official Python downloads page"
        )

    headers = {
        "Authorization": f"Bearer {settings.TAVILY_API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "query": query,
        "max_results": max_results,
        "search_depth": search_depth,
        "topic": topic,
        "include_answer": False,
        "include_raw_content": False,
    }

    if preferred_domains:
        payload["include_domains"] = preferred_domains

    start_time = time.perf_counter()

    try:
        response = requests.post(
            TAVILY_SEARCH_URL,
            headers=headers,
            json=payload,
            timeout=REQUEST_TIMEOUT,
        )

        response.raise_for_status()
        data = response.json()

        if not data.get("results") and preferred_domains:
            logger.warning(
                "No results from preferred domains %s. Retrying broadly.",
                preferred_domains,
            )

            payload.pop("include_domains", None)

            response = requests.post(
                TAVILY_SEARCH_URL,
                headers=headers,
                json=payload,
                timeout=REQUEST_TIMEOUT,
            )

            response.raise_for_status()
            data = response.json()

    except requests.exceptions.Timeout as exc:
        logger.warning("Tavily search timed out.")
        raise RuntimeError("Web search timed out.") from exc

    except requests.exceptions.HTTPError as exc:
        status_code = exc.response.status_code
        logger.error("Tavily returned HTTP status %s.", status_code)
        raise RuntimeError(
            f"Web search service returned HTTP {status_code}."
        ) from exc

    except requests.exceptions.RequestException as exc:
        logger.error("Tavily connection failed.")
        raise RuntimeError(
            "Could not connect to web search service."
        ) from exc

    except ValueError as exc:
        logger.error("Tavily returned invalid JSON.")
        raise RuntimeError(
            "Invalid response from web search service."
        ) from exc

    latency_seconds = round(time.perf_counter() - start_time, 4)

    results = []

    for item in data.get("results", []):
        results.append(
            {
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "content": item.get("content", ""),
                "score": item.get("score", 0.0),
                "published_date": item.get("published_date"),
            }
        )

    return {
        "query": query,
        "results": results,
        "result_count": len(results),
        "preferred_domains": preferred_domains,
        "latency_seconds": latency_seconds,
    }
