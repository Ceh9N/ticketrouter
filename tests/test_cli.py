from ticketrouter.__main__ import main


def test_check_confirms_the_data(capsys):
    assert main(["check"]) == 0
    assert "matches the generator (3000 tickets)" in capsys.readouterr().out


def test_evaluate_prints_the_report(capsys):
    assert main(["evaluate", "--split", "train"]) == 0
    out = capsys.readouterr().out
    assert "Split: train, 1800 tickets" in out
