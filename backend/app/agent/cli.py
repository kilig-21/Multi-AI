import argparse
import sys

from app.agent.model import ModelReply, scripted_model


def run(prompt: str, mode: str) -> ModelReply:
    if mode == "scripted":
        return scripted_model(prompt)
    raise NotImplementedError("真实模型模式尚未接入；当前只验证脚本化夹具。")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="本地 Agent CLI（脚本化模型夹具）")
    parser.add_argument("prompt", help="交给模型的一句话")
    parser.add_argument(
        "--mode",
        choices=("scripted", "real"),
        default="scripted",
        help="模型模式，默认 scripted",
    )
    args = parser.parse_args(argv)

    try:
        reply = run(args.prompt, args.mode)
    except NotImplementedError as exc:
        print(f"[{args.mode}] 不可用：{exc}", file=sys.stderr)
        return 2

    print(f"[mode={reply.mode}] {reply.text}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
