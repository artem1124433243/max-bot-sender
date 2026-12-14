from typing import Optional

from .. import storage


def publications(
    publish_date: Optional[str] = None,
    channel_id: Optional[int] = None,
    status: Optional[str] = None,
    limit: int = 100,
) -> list:
    return storage.list_publications(
        publish_date=publish_date,
        channel_id=channel_id,
        status=status,
        limit=limit,
    )


def runs(limit: int = 50) -> list:
    return storage.list_runs(limit=limit)


def run_details(run_id: int) -> Optional[dict]:
    data = storage.get_run(run_id)
    if data is None:
        return None
    data["results"] = storage.list_run_results(run_id)
    return data
