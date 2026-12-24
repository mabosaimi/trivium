import json
import re
from pathlib import Path

import httpx

DUMP = re.compile(r"/pageviews-(\d{6})-user\.bz2$")
TOTAL = re.compile(r"/aggregate/([^/]+)/all-access/user/monthly/(\d{6})0100/")
PARTS = {
    "info": ("lastrevid", "modified"),
    "labels": ("labels",),
    "aliases": ("aliases",),
    "descriptions": ("descriptions",),
    "claims": ("claims",),
}


class FixtureTransport(httpx.BaseTransport):
    """Answers for every source from a folder of files, so the pipeline runs with no network."""

    def __init__(self, root: Path):
        self.root = root

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        host, path, params = request.url.host, request.url.path, request.url.params
        # By its path alone: the files may be asked from a mirror.
        if found := DUMP.search(path):
            return self._file(self.root / "dumps" / f"pageviews-{found[1]}-user.bz2")
        if host == "wikimedia.org" and (found := TOTAL.search(path)):
            return self._file(self.root / "totals" / found[1] / f"{found[2]}.json")
        if host == "qrank.toolforge.org":
            return self._file(self.root / "qrank.csv.gz")
        if host == "www.wikidata.org" and params.get("action") == "wbgetentities":
            return httpx.Response(200, json=self._items(params))
        if params.get("action") == "query" and "pageids" in params:
            return httpx.Response(200, json=self._pages(host.removesuffix(".org"), params["pageids"]))
        raise LookupError(f"not in the fixtures: {request.url}")

    def _file(self, path: Path) -> httpx.Response:
        return httpx.Response(200, content=path.read_bytes()) if path.exists() else httpx.Response(404)

    def _items(self, params: httpx.QueryParams) -> dict:
        kept = {"id", *(name for part in params["props"].split("|") for name in PARTS[part])}
        languages = set(params["languages"].split("|")) if "languages" in params else None
        entities = {}
        for qid in params["ids"].split("|"):
            path = self.root / "wikidata" / f"{qid}.json"
            if not path.exists():
                # An ID the sample lacks fails the whole request, as an ID that cannot be an item's does live.
                return {"error": {"code": "no-such-entity", "info": f"no item {qid}", "id": qid}}
            entity = {name: value for name, value in json.loads(path.read_bytes()).items() if name in kept}
            for part in ("labels", "aliases", "descriptions"):
                if languages is not None and part in entity:
                    entity[part] = {lang: found for lang, found in entity[part].items() if lang in languages}
            entities[qid] = entity
        return {"entities": entities, "success": 1}

    def _pages(self, wiki: str, asked: str) -> dict:
        known = json.loads((self.root / "wiki" / wiki / "pages.json").read_bytes())
        pages = []
        for page_id in asked.split("|"):
            page = known.get(page_id)
            if page is None:
                pages.append({"pageid": int(page_id), "missing": True})
                continue
            item = {"pageprops": {"wikibase_item": page["qid"]}} if page["qid"] else {}
            pages.append({"pageid": int(page_id), "ns": page["ns"], "title": page["title"], **item})
        return {"batchcomplete": True, "query": {"pages": pages}}
