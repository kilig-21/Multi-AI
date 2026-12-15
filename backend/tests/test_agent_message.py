import pytest
from pydantic import ValidationError

from app.agent.messages import (
    ModelMessage,
    ToolCall,
    handle_call,
    read_file,
)


registry = {
    "read_file": read_file
}


# 测试正常工具调用
def test_handle_call_success():
    call = ToolCall(
        call_id="call_001",
        tool_name="read_file",
        arguments={"path": "README.md"}
    )

    result = handle_call(call, registry)

    assert result.ok is True
    assert result.call_id == call.call_id
    assert result.output == "模拟读取了 README.md"


# 测试未知工具
def test_unknown_tool():
    call = ToolCall(
        call_id="call_002",
        tool_name="missing",
        arguments={}
    )

    result = handle_call(call, registry)

    assert result.ok is False
    assert result.call_id == call.call_id
    assert result.error == "unknown_tool: missing"


# 测试错误参数
def test_invalid_arguments():
    call = ToolCall(
        call_id="call_003",
        tool_name="read_file",
        arguments={}
    )

    result = handle_call(call, registry)

    assert result.ok is False
    assert result.call_id == call.call_id
    assert result.error.startswith("invalid_arguments:")
    assert "path" in result.error


# 测试非法消息角色
def test_invalid_role():
    with pytest.raises(ValidationError):
        ModelMessage(role="system", content="你好")


# 测试空消息
def test_empty_content():
    with pytest.raises(ValidationError):
        ModelMessage(role="user", content="")
