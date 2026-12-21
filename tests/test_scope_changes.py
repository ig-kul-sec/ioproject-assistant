"""Added to / removed from a sprint after it started, from the Jira change history (dashboards/sprint-retro)."""
import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("zoneinfo")

DASH = Path(__file__).resolve().parents[1] / "dashboards" / "sprint-retro"
spec = importlib.util.spec_from_file_location("sprint_retro_scope", DASH / "scope_changes.py")
scope = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scope)

SID = 1087
START = scope.sc._local("2026-12-15T13:01:53.458Z")  # 08:01 in New York
END = scope.sc._local("2026-12-22T01:00:00.000Z")


def change(when, before, after):
    return {"created": when, "items": [{"field": "Sprint", "from": before, "fromString": "", "to": after, "toString": ""}]}


def issue(created, *histories):
    return {"key": "COR-1", "fields": {"created": created}, "changelog": {"histories": list(histories)}}


def run(i, member_now, cutoff=None):
    return scope.classify(i, SID, START, cutoff or scope.sc._local("2026-12-21T12:00:00.000-0500"), member_now)


def test_added_after_the_start():
    i = issue("2026-12-15T08:16:04.193-0500", change("2026-12-15T09:20:23.091-0500", "", "1087"))  # 79 minutes after the start
    assert run(i, True) == (True, False)


def test_original_member_is_neither():
    i = issue("2026-12-10T09:00:00.000-0500", change("2026-12-11T09:00:00.000-0500", "", "1087"))
    assert run(i, True) == (False, False)


def test_added_before_the_start_on_the_same_day_is_not_a_change():
    i = issue("2026-12-14T09:00:00.000-0500", change("2026-12-15T07:30:00.000-0500", "", "1087"))  # before 08:01
    assert run(i, True) == (False, False)


def test_removed_after_the_start():
    i = issue("2026-12-10T09:00:00.000-0500", change("2026-12-11T09:00:00.000-0500", "", "1087"),
              change("2026-12-17T10:00:00.000-0500", "1087", ""))
    assert run(i, False) == (False, True)


def test_removed_with_no_earlier_history_was_an_original_member():
    i = issue("2026-12-10T09:00:00.000-0500", change("2026-12-17T10:00:00.000-0500", "1087", "1088"))  # created straight into the sprint
    assert run(i, False) == (False, True)


def test_created_straight_into_the_sprint_after_the_start_counts_as_added():
    i = issue("2026-12-16T11:00:00.000-0500")  # no Sprint history entry at all
    assert run(i, True) == (True, False)


def test_an_issue_that_was_never_in_the_sprint_is_neither():
    assert run(issue("2026-12-16T11:00:00.000-0500"), False) == (False, False)  # created after the start, never in sprint 1087
    other = issue("2026-12-16T11:00:00.000-0500", change("2026-12-16T11:05:00.000-0500", "", "1090"))
    assert run(other, False) == (False, False)


def test_created_into_the_sprint_after_the_start_and_then_removed_is_added_and_removed():
    i = issue("2026-12-16T11:00:00.000-0500", change("2026-12-17T09:00:00.000-0500", "1087", ""))
    assert run(i, False) == (True, True)


def test_created_before_the_start_with_no_history_is_original():
    assert run(issue("2026-12-12T11:00:00.000-0500"), True) == (False, False)


def test_removed_and_added_back_stays_original():
    i = issue("2026-12-10T09:00:00.000-0500", change("2026-12-11T09:00:00.000-0500", "", "1087"),
              change("2026-12-16T10:00:00.000-0500", "1087", ""), change("2026-12-16T10:05:00.000-0500", "", "1087"))
    assert run(i, True) == (False, False)


def test_added_then_removed_is_both_added_and_removed():
    i = issue("2026-12-10T09:00:00.000-0500", change("2026-12-16T09:00:00.000-0500", "", "1087"),
              change("2026-12-17T09:00:00.000-0500", "1087", ""))
    assert run(i, False) == (True, True)  # as in Jira's Sprint Report, which lists it under added and under removed


def test_auto_carried_in_after_the_start_then_moved_on_is_added_and_removed():
    # sprint 1087 started 08:01; the previous sprint was completed at 08:16 and carried the issue in, it moved on later
    i = issue("2026-11-01T09:00:00.000-0500", change("2026-12-15T08:16:00.000-0500", "1086", "1086, 1087"),
              change("2026-12-16T09:00:00.000-0500", "1086, 1087", "1086, 1088"))
    assert run(i, False) == (True, True)


def test_carry_over_keeps_the_closed_sprint_so_it_is_not_a_removal():
    # completing sprint 1087 moves the issue on: the Sprint field goes from "1087" to "1087, 1088"
    i = issue("2026-12-10T09:00:00.000-0500", change("2026-12-11T09:00:00.000-0500", "", "1087"),
              change("2026-12-22T01:00:05.000+0000", "1087", "1087, 1088"))
    assert run(i, True) == (False, False)


def test_changes_after_the_sprint_closed_are_ignored():
    closed = scope.sc._local("2026-12-22T01:00:00.000Z")
    late = issue("2026-12-10T09:00:00.000-0500", change("2026-12-11T09:00:00.000-0500", "", "1087"),
                 change("2026-12-30T10:00:00.000-0500", "1087", ""))
    assert run(late, False, closed) == (False, False)


def test_other_sprints_and_other_fields_do_not_count():
    i = issue("2026-12-10T09:00:00.000-0500", change("2026-12-16T09:00:00.000-0500", "1086", "1086, 1090"))
    i["changelog"]["histories"].append({"created": "2026-12-16T09:00:00.000-0500",
                                        "items": [{"field": "status", "from": "1", "to": "3"}]})
    assert run(i, False) == (False, False)
    assert scope.sprint_events(i, SID) == []


def test_cutoff_is_the_earliest_of_planned_end_completion_and_now():
    now = scope.sc._local("2026-12-21T12:00:00.000-0500")
    late = {"endDate": "2026-12-14T19:00:00.000Z", "completeDate": "2026-12-15T12:58:31.514Z"}  # completed a day late
    assert scope.cutoff_of(late, now) == scope.sc._local("2026-12-14T19:00:00.000Z")
    assert scope.cutoff_of({"endDate": "2026-12-22T01:00:00.000Z"}, now) == now  # active sprint: now
    early = {"endDate": "2026-12-22T01:00:00.000Z", "completeDate": "2026-12-18T10:00:00.000Z"}
    assert scope.cutoff_of(early, now) == scope.sc._local("2026-12-18T10:00:00.000Z")
    assert scope.cutoff_of({}, now) == now


def test_loaded_names_come_from_the_dataset_jql():
    assert scope.loaded_names()[-1].startswith("I&O 26.")


def test_scope_file_is_not_committed():
    gi = (DASH.parents[1] / ".gitignore").read_text(encoding="utf-8")
    assert "dashboards/*/scope.json" in gi
