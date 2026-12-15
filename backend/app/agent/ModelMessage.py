from app.agent.messages import ModelMessage, ToolCall, ToolResult
from pydantic import ValidationError

print(ModelMessage(role = "user", content = "hello"))

try:
    ModelMessage(role ="system",content = "你好")
except ValidationError as e:
    print(e)

try:
    ModelMessage(role="user", content="")
except ValidationError as e:
    print(e)


call = ToolCall(
    call_id = "call_001",
    tool_name = 'read_file',
    arguments = {"path":"README.md"}
)
print(call)
print(call.call_id)
print(call.tool_name)
print(call.arguments)
print(call.arguments["path"])

# 测试工具执行成功
result = ToolResult(
    call_id=call.call_id,
    ok=True,
    output="这是 README 文件的内容"
)

print(result)

# 测试工具执行失败
failed_result = ToolResult(
    call_id=call.call_id,
    ok=False,
    error="文件不存在"
)

print(failed_result)

# 测试成功但没有返回内容
try:
    ToolResult(call_id=call.call_id, ok=True)
except ValidationError as e:
    print(e)

# 测试失败但没有错误信息
try:
    ToolResult(call_id=call.call_id, ok=False)
except ValidationError as e:
    print(e)


