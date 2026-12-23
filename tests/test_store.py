from rumor_mill.models import Version
from rumor_mill.store import RunLog


def test_run_log_round_trip(tmp_path):
    versions = [
        Version(id=0, parent_id=None, holder="Agnes", text="pie"),
        Version(id=1, parent_id=0, holder="Bert", text="goat", similarity=0.0),
    ]
    log = RunLog.create(tmp_path, {})
    for v in versions:
        log.append(v)
    assert RunLog.latest(tmp_path).read() == versions
