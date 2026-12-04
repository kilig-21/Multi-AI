from app.agent.cli import main
from app.agent.model import scripted_model


def test_scripted_model_is_deterministic() -> None:
    first = scripted_model("  帮我  总结 README ")
    second = scripted_model("  帮我  总结 README ")

    assert first == second
    assert first.mode == "scripted"
    assert first.text == "脚本化模型收到：帮我 总结 README"


def test_cli_prints_mode_and_reply(capsys) -> None:
    exit_code = main(["帮我查看 README"])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert captured.out == "[mode=scripted] 脚本化模型收到：帮我查看 README\n"


def test_cli_real_mode_fails_cleanly(capsys) -> None:
    exit_code = main(["帮我查看 README", "--mode", "real"])
    captured = capsys.readouterr()

    assert exit_code == 2
    assert "[real] 不可用" in captured.err
    assert "真实模型模式尚未接入" in captured.err