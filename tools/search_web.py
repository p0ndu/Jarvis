import requests

SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_web",
        "description": "Look up quick factual information or recent news on the internet.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search term or question to look up",
                }
            },
            "required": ["query"],
        },
    },
}


def run(args: dict, TOOLS_CONTEXT=None) -> str:
    query = args.get("query", "")
    ctx = TOOLS_CONTEXT or {}
    searxng_url = ctx.get("SEARXNG_URL", "http://localhost:8080")

    try:
        res = requests.get(
            f"{searxng_url}/search",
            params={"q": query, "format": "json"},
            timeout=10,
        )

        res.raise_for_status()
        data = res.json()
    except requests.exceptions.Timeout:
        return "Search timed out"
    except requests.exceptions.ConnectionError:
        return "Couldnt reach searXNG"
    except Exception as e:
        return f"search failed: {e}"

    results = data.get("results", [])
    if not results:
        return f"No results found for {query}"

    # sort and take top 10 results
    results_sorted = sorted(results, key=lambda r: r.get("score", 0), reverse=True)[:5]

    # compile results
    formatted = []
    for res in results_sorted:
        title = res.get("title", "Untitled").strip()
        url = res.get("url", "")
        content = res.get("content", "").strip()

        # trim to 300 chars to avoid context bloat
        if len(content) > 300:
            content = content[:300].rsplit(" ", 1)[0] + "..."

        # if it has no content, just return the title
        if not content:
            formatted.append(f"- {title}\n {url}")
        # return full details
        else:
            formatted.append(f"-{title}\n {url}\n {content}")

        # build string and output
    return "\n\n".join(formatted)
