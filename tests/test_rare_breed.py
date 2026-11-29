"""First-run question "Do you own a RareBreed product?" (ui._rare_breed_check): Yes = SHAME and setup stops, with
nothing saved or deleted, so the next start asks again; No carries on with setup."""
import pytest

from conftest import atf, ui

QUESTION = "Do you own a RareBreed product?"
QUIT = lambda kw: "quit"  # noqa: E731


def test_yes_says_shame_and_stops(sandbox, answers, screen):
    before = sorted(p.relative_to(sandbox) for p in sandbox.rglob("*"))
    answers(True, True)                                   # accept the disclaimer; yes
    with pytest.raises(SystemExit) as e:
        ui.menu()
    assert e.value.code == 0 and answers.asked == [("confirm", "I understand and accept"), ("confirm", QUESTION)]
    assert "SHAME" in screen.getvalue()
    assert answers.kw[QUESTION]["auto_enter"] is False and answers.kw[QUESTION]["default"] is False
    assert sorted(p.relative_to(sandbox) for p in sandbox.rglob("*")) == before   # nothing saved, nothing deleted


def test_the_next_start_asks_again_and_no_carries_on(sandbox, answers):
    answers(True, True)
    with pytest.raises(SystemExit):
        ui.menu()
    answers(True, False, None)                            # now no; then Ctrl-C at the next setup question
    with pytest.raises(SystemExit, match="Setup not completed"):
        ui.menu()
    assert answers.asked[-2:] == [("confirm", QUESTION), ("select", "Who files the Form 1s?")]


def test_ctrl_c_at_the_question_stops_setup(sandbox, answers):
    answers(True, None)
    with pytest.raises(SystemExit, match="Setup not completed"):
        ui.menu()
    assert not (atf.DATA / "trust.yaml").exists()


def test_settings_never_ask_it(sandbox, configured, answers):
    answers(lambda kw: ui.settings_flow, None, QUIT)       # Settings: cancel at the first question
    ui.menu()
    assert ("confirm", QUESTION) not in answers.asked
