import json
from types import SimpleNamespace

import pytest
from openai import APIConnectionError
from typer.testing import CliRunner

from rumor_mill import cli, worker
from rumor_mill.config import Settings
from rumor_mill.store import RunLog

# What each kind of run is started with here, kept small.
KINDS = {
    "run": ["--length", "4"],
    "town": [],
    "fade": ["--chains", "1", "--length", "3"],
    "card": ["--chains", "1", "--length", "3"],
}


class Model:
    """Stands in for the server. Replies depend on the request count, as seeds do."""

    fail_at = None
    error: BaseException = RuntimeError("boom")
    made = 0

    def __init__(self, settings, *, seed):
        self.seed, self.calls = seed, 0

    def complete(self, system, user, *, temperature, schema=None):
        self.calls += 1
        Model.made += 1
        if Model.made == Model.fail_at:
            raise Model.error
        if schema:
            return json.dumps(
                {
                    "who": "Marta",
                    "did_what": "kept the shop shut",
                    "to_whom": "",
                    "where": "the bakery",
                    "why": [],
                }
            )
        return f"The shop stayed shut, take {self.seed + self.calls}."


@pytest.fixture(autouse=True)
def model(monkeypatch):
    monkeypatch.setattr(worker, "OpenAICompatibleLLM", Model)
    Model.fail_at, Model.made, Model.error = None, 0, RuntimeError("boom")


def invoke(*args):
    return CliRunner().invoke(cli.app, [str(a) for a in args])


def start(runs, kind, *extra):
    result = invoke("init", kind, *KINDS[kind], "--seed", 7, "--runs", runs, *extra)
    assert result.exit_code == 0, result.output
    return RunLog(runs / result.output.strip())


def test_init_calls_no_model(tmp_path):
    run = start(tmp_path, "fade")
    assert Model.made == 0
    assert run.status()["state"] == "pending"
    assert not run.results_file.exists()


@pytest.mark.parametrize("kind", KINDS)
def test_a_resumed_run_matches_an_uninterrupted_one(tmp_path, kind):
    whole = start(tmp_path / "whole", kind)
    assert invoke("work", "--runs", tmp_path / "whole").exit_code == 0
    total = Model.made

    broken = start(tmp_path / "broken", kind)
    Model.made, Model.fail_at = 0, 3
    assert invoke("work", "--runs", tmp_path / "broken").exit_code == 1
    assert broken.status()["state"] == "stopped"
    assert "RuntimeError: boom" in broken.log_file.read_text()

    Model.made, Model.fail_at = 0, None
    assert invoke("work", "--runs", tmp_path / "broken").exit_code == 0
    assert Model.made == total - 2  # the two logged calls are not made again
    assert broken.results_file.read_bytes() == whole.results_file.read_bytes()
    assert broken.status()["state"] == "done"


def test_a_line_cut_off_by_a_crash_is_done_again(tmp_path):
    run = start(tmp_path, "fade")
    invoke("work", "--runs", tmp_path)
    expected = run.results_file.read_bytes()
    for file in (run.calls_file, run.results_file):
        file.write_bytes(file.read_bytes()[:-10])
    run.save_status(state="running")  # as a killed process leaves it

    Model.made = 0
    assert invoke("work", "--runs", tmp_path).exit_code == 0
    assert Model.made == 1
    assert run.results_file.read_bytes() == expected
    assert "ended without saying why" in run.log_file.read_text()


def test_a_changed_prompt_stops_the_run_and_keeps_its_results(tmp_path):
    run = start(tmp_path, "fade")
    Model.fail_at = 3
    invoke("work", "--runs", tmp_path)
    kept = run.results_file.read_bytes()
    calls = [json.loads(line) for line in run.calls_file.read_text().splitlines()]
    calls[0]["system"] = "an older prompt"
    run.calls_file.write_text("".join(json.dumps(c) + "\n" for c in calls))

    assert invoke("work", "--runs", tmp_path).exit_code == 1
    assert run.status()["state"] == "failed"
    assert run.results_file.read_bytes() == kept


def test_a_run_that_keeps_failing_is_given_up_on(tmp_path):
    run = start(tmp_path, "fade")
    for expected in ("stopped", "stopped", "failed"):
        Model.made, Model.fail_at = 0, 1
        invoke("work", "--runs", tmp_path)
        assert run.status()["state"] == expected

    Model.made, Model.fail_at = 0, None
    invoke("work", "--runs", tmp_path)
    assert Model.made == 0
    assert invoke("work", "--runs", tmp_path, "--retry-failed").exit_code == 0
    assert run.status()["state"] == "done"


def test_an_unreachable_server_is_not_counted_against_the_run(tmp_path):
    run = start(tmp_path, "fade")
    Model.error = APIConnectionError(request=SimpleNamespace(headers={}))
    for _ in range(4):
        Model.made, Model.fail_at = 0, 1
        assert invoke("work", "--runs", tmp_path).exit_code == 1
    assert run.status()["state"] == "stopped"
    assert run.status()["failures"] == 0


def test_a_stop_request_is_logged(tmp_path):
    run = start(tmp_path, "fade")
    Model.fail_at, Model.error = 2, worker.Stopped("SIGTERM")
    assert invoke("work", "--runs", tmp_path).exit_code == 130
    assert run.status()["state"] == "stopped"
    assert "stopped by SIGTERM after 1 calls" in run.log_file.read_text()


def test_the_log_holds_what_was_printed(tmp_path):
    result = invoke("fade", "--chains", "1", "--length", "2", "--runs", tmp_path)
    assert result.exit_code == 0, result.output
    (run,) = RunLog.all(tmp_path)
    log = run.log_file.read_text()
    assert "Readings that still match the news" in log and "finished" in log


def test_runs_for_another_model_are_left_alone(tmp_path, monkeypatch):
    run = start(tmp_path, "fade")
    monkeypatch.setenv("RUMOR_LLM_MODEL", "another")
    assert "Skipping" in invoke("work", "--runs", tmp_path).output
    assert run.status()["state"] == "pending"
    assert "pending" in invoke("status", "--runs", tmp_path).output


@pytest.mark.parametrize(
    "old, why",
    [
        ({"kind": "mix"}, "no mix command"),
        ({"kind": "town", "tell": 2}, "option that has been removed"),
        ({"kind": "fade", "separate": True}, "option that has been removed"),
    ],
)
def test_an_old_run_that_can_no_longer_be_done_is_skipped(tmp_path, old, why):
    left = RunLog.create(tmp_path, {**old, "model": Settings().llm_model, "seed": 1})
    later = start(tmp_path, "card")

    result = invoke("work", "--runs", tmp_path)
    assert result.exit_code == 0, result.output
    assert why in result.output
    assert left.status()["state"] == "pending"
    assert later.status()["state"] == "done"
    assert old["kind"] in invoke("status", "--runs", tmp_path).output
