"""Pull the Bloomberg series of config/bloomberg.yaml through the terminal's desktop API, inside a fixed budget.

Usage: python scripts/bbg_pull.py verify              the last 10 days of every confirmed series; stores nothing
       python scripts/bbg_pull.py backfill [role]     full history; stops itself at the budget and resumes on the next run
       python scripts/bbg_pull.py daily               the newest days of every stored series
       python scripts/bbg_pull.py usage               what the log says was charged; sends nothing
       python scripts/bbg_pull.py ping                open and close a session with the terminal; asks for no data

Everything except the two functions that talk to the terminal is in ig_oas/data/bbg_plan.py and is tested without one.
Those two functions follow Bloomberg's published request and response pattern and were NOT run where they were
written: there is no terminal at home. If the installed blpapi behaves differently, fix only them.
Instructions: copilot-implement.md.
"""
import sys

import pandas as pd

from ig_oas.config import ROOT, load_bloomberg_config
from ig_oas.data import bbg_plan, bbg_store


def start_session(host: str = "localhost", port: int = 8194):
    try:
        import blpapi                               # only this file may import it (tests/test_no_bloomberg_imports.py)
    except ImportError:
        sys.exit("blpapi is not installed in this environment. It is not part of `uv sync`: Jeff installs it by hand, as Bloomberg.MD describes.")

    options = blpapi.SessionOptions()
    options.setServerHost(host)
    options.setServerPort(port)
    session = blpapi.Session(options)
    if not session.start():
        raise RuntimeError("no Bloomberg session: is the terminal running and logged in on this PC?")
    if not session.openService("//blp/refdata"):
        raise RuntimeError("the Bloomberg reference data service did not open")
    return session


def fetch_history(session, ticker: str, field: str, start: str, end: str, timeout_ms: int = 30_000) -> list[tuple]:
    """Daily values of one field of one security between two yyyymmdd dates: a list of (date, float)."""
    import blpapi

    request = session.getService("//blp/refdata").createRequest("HistoricalDataRequest")
    request.getElement("securities").appendValue(ticker)
    request.getElement("fields").appendValue(field)
    request.set("startDate", start)
    request.set("endDate", end)
    request.set("periodicitySelection", "DAILY")
    request.set("nonTradingDayFillOption", "ACTIVE_DAYS_ONLY")
    session.sendRequest(request)
    rows = []
    while True:
        event = session.nextEvent(timeout_ms)
        if event.eventType() == blpapi.Event.TIMEOUT:
            raise TimeoutError(f"{ticker} {field}: no response in {timeout_ms} ms")
        for message in event:
            if message.hasElement("responseError"):
                raise RuntimeError(f"{ticker} {field}: {message.getElement('responseError')}")
            if not message.hasElement("securityData"):
                continue
            data = message.getElement("securityData")
            if data.hasElement("securityError"):
                raise RuntimeError(f"{ticker}: {data.getElement('securityError')}")
            if data.hasElement("fieldExceptions") and data.getElement("fieldExceptions").numValues() > 0:
                raise RuntimeError(f"{ticker} {field}: {data.getElement('fieldExceptions')}")
            values = data.getElement("fieldData")
            for i in range(values.numValues()):
                row = values.getValueAsElement(i)
                if row.hasElement(field):
                    rows.append((row.getElementAsDatetime("date"), row.getElementAsFloat(field)))
        if event.eventType() == blpapi.Event.RESPONSE:
            return rows


def usage(cfg: dict) -> str:
    budget = cfg["budget"]
    used = bbg_store.spent(bbg_store.read_log(ROOT / cfg["usage_log"]), pd.Timestamp.now(), budget["window_hours"])
    return (f"charged in the last {budget['window_hours']} hours: {used['points']:,} of {budget['max_points_per_window']:,} values, "
            f"{used['requests']} of {budget['max_requests_per_window']} requests")


def main(argv: list[str]) -> int:
    cfg = load_bloomberg_config()
    if argv == ["usage"]:
        print(usage(cfg))
        return 0
    if argv == ["ping"]:
        start_session().stop()
        print("the terminal answered: a session opened and closed. No data was requested and nothing was charged.")
        return 0
    roles = bbg_plan.ROLE_ORDER
    if len(argv) == 2 and argv[0] == "backfill" and argv[1] in bbg_plan.ROLE_ORDER:
        roles, argv = (argv[1],), argv[:1]
    if argv not in (["verify"], ["backfill"], ["daily"]):
        sys.exit(__doc__)
    ids, refused = bbg_plan.pullable(cfg["series"], roles)
    for sid, reason in refused.items():
        print(f"skipped {sid}: {reason}")
    if not ids:
        print("nothing to pull: no series of this role is confirmed in config/bloomberg.yaml")
        return 0
    session = start_session()
    try:
        result = bbg_plan.run(cfg, argv[0], lambda t, f, a, b: fetch_history(session, t, f, a, b), ROOT, pd.Timestamp.today().normalize(), roles)
    finally:
        session.stop()
    print(result["rows"].to_string(index=False))
    if result["stopped"]:
        print(result["stopped"])
    print(usage(cfg))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
