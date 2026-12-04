from dataclasses import dataclass
from typing import Literal

Mode = Literal["scripted", "real"]


@dataclass(frozen=True)
class ModelReply:
    text: str
    mode: Mode


def scripted_model(prompt: str) -> ModelReply:
    normalized = " ".join(prompt.split())
    return ModelReply(
        text=f"脚本化模型收到：{normalized}",
        mode="scripted",
    )
