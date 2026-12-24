import logging
from datetime import date

import httpx

from trivium.http import Http
from trivium.state import State, quote

QRANK_URL = "https://qrank.toolforge.org/download/qrank.csv.gz"
QRANK = {"qid": "VARCHAR", "qrank": "BIGINT"}
DOWNLOADS = 3
META = {"fetched_on": "DATE", "total": "BIGINT"}

log = logging.getLogger(__name__)


def load_qrank(http: Http, state: State, today: date, max_age_days: int = 30) -> None:
    if state.exists("qrank") and state.exists("qrank_meta"):
        (fetched_on,) = state.con.execute(
            f"select max(fetched_on) from {state.table('qrank_meta')}"
        ).fetchone()
        if fetched_on is not None and (today - fetched_on).days < max_age_days:
            return
    state.root.mkdir(parents=True, exist_ok=True)
    download = state.root / "qrank.csv.gz"
    try:
        for attempt in range(1, DOWNLOADS + 1):
            try:
                with download.open("wb") as out:
                    for chunk in http.stream(QRANK_URL):
                        out.write(chunk)
                break
            except httpx.TransportError:
                if attempt == DOWNLOADS:
                    raise
        items = state.write(
            "qrank",
            f"select Entity as qid, QRank as qrank from read_csv({quote(str(download))}, header = true, "
            "compression = 'gzip', columns = {'Entity': 'VARCHAR', 'QRank': 'BIGINT'})",
        )
        state.write(
            "qrank_meta",
            f"select date {quote(today.isoformat())} as fetched_on, cast(sum(qrank) as bigint) as total "
            f"from {state.table('qrank')}",
        )
    finally:
        download.unlink(missing_ok=True)
    log.info("QRank: %s items", f"{items:,}")
