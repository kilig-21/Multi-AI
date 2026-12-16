from typing import Literal
from pydantic import BaseModel,Field,model_validator, ValidationError

#定义工具请求的"DTO"
class ToolCall(BaseModel):
    call_id: str = Field(min_length=1)
    tool_name: str = Field(min_length=1)
    arguments: dict[str, object]

#定义模型回答的"DTO"
class ModelMessage(BaseModel):
    role: Literal["user", "assistant", "tool"]
    content: str = Field(min_length = 1)

    #模型发出的工具调用请求
    tool_call: ToolCall | None = None

    #工具返回结果所对应的调用ID
    tool_call_id: str | None = Field(default = None,min_length=1)



#定义工具执行结果的DTO
class ToolResult(BaseModel):
    call_id: str = Field(min_length=1)
    ok:bool
    output:str | None = Field(default=None,min_length=1)
    error: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")         #mode="after" 表示在各个字段通过基础校验之后，再执行这个方法。
    def validate_result(self):
        if self.ok and self.output is None:
            raise ValueError("工具执行成功时，output 不能为空")

        if not self.ok and self.error is None:
            raise ValueError("工具执行失败时，error 不能为空")

        return self

# 定义读取文件工具的参数
class ReadFileArgs(BaseModel):
    path: str = Field(min_length = 1)

# 模拟读取文件工具
def read_file(arguments: dict[str, object]) -> str:
    args = ReadFileArgs.model_validate(arguments)
    return f"模拟读取了 {args.path}"

def handle_call(call: ToolCall,registry: dict) -> ToolResult:
    tool = registry.get(call.tool_name)

    if tool is None:
        return ToolResult(
            call_id = call.call_id,
            ok = False,
            error=f"unknown_tool: {call.tool_name}",
        )

    try:
        output = tool(call.arguments)
    except ValidationError as e:
        return ToolResult(
            call_id=call.call_id,
            ok=False,
            error=f"invalid_arguments: {e}",
        )

    return ToolResult(
        call_id=call.call_id,
        ok=True,
        output=output,
    )


