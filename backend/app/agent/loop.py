from pathlib import Path
from pydantic import BaseModel, Field
from .messages import ModelMessage, ToolCall,handle_call

#定义搜索工具的参数
class SearchNotesArgs(BaseModel):
    keyword: str = Field(min_length=1)

#定义笔记文件的路径
NOTES_PATH = (
    # resolve():将路径解析为绝对路径。 parents[2] :获取上级目录
    # 获得的就是 backend 目录的路径对象:/ "tests" / "fixtures" / "notes.md"
    Path(__file__).resolve().parents[2]
    / "tests"
    / "fixtures"
    / "notes.md"
)

#搜索笔记函数
def search_notes(arguments: dict[str,object]) -> str:

    #校验工具参数
    args = SearchNotesArgs.model_validate(arguments)

    #读取文件内容
    content = NOTES_PATH.read_text(encoding="utf-8")

    #保存匹配的行
    matches= []

    # 逐行搜索
    for line in content.splitlines():
        if args.keyword in line:
            matches.append(line)

    if not matches:
        return "no matches"

    return "\n".join(matches)

# 脚本化模型
def scripted_model(messages: list[ModelMessage]) -> ModelMessage:

    # 获取最后一条消息
    last_message = messages[-1]

    # 第一轮：收到用户的问题
    if last_message.role == "user":
        return ModelMessage(
            role="assistant",
            content="我来搜索一下 Python 基础相关的笔记。",
            tool_call=ToolCall(
                call_id="call_001",
                tool_name="search_notes",
                arguments={"keyword": "Python基础"}
            )
        )

    # 第二轮：第一次搜索没有找到结果
    if (
        last_message.role == "tool"
        and last_message.content == "no matches"
        and last_message.tool_call_id == "call_001"
    ):
        return ModelMessage(
            role="assistant",
            content="没有找到相关笔记，我换一个关键词试试。",
            tool_call=ToolCall(
                call_id="call_002",
                tool_name="search_notes",
                arguments={"keyword": "Python"}
            )
        )

    # 第三轮：根据搜索结果生成最终答案
    if (
        last_message.role == "tool"
        and last_message.tool_call_id == "call_002"
    ):
        if last_message.content == "no matches":
            return ModelMessage(
                role="assistant",
                content="换词搜索后仍然没有找到相关笔记。"
            )

        return ModelMessage(
            role="assistant",
            content=f"根据 notes.md 中的记录：\n{last_message.content}"
        )

    raise ValueError("未预期的消息状态")

#Agent_循环
def run_agent(
    messages:list[ModelMessage],
    model,
    registry:dict
) -> tuple[list[ModelMessage],str]:

    while True:
        # 1:将历史消息传给模型
        response = model(messages)

        # 2.保存模型的回复
        messages.append(response)

        # 3.如果模型没有请求工具,结束循环
        if response.tool_call is None:
            return messages, response.content

        # 4.获取模型发出的工具调用请求
        call = response.tool_call

        # 5. 执行工具
        result = handle_call(call, registry)

        # 6. 检查工具是否执行成功
        if not result.ok:
            raise RuntimeError(
                f"工具调用失败：{result.call_id}，{result.error}"
            )

        # 7. 将工具执行结果转换为模型消息
        tool_message = ModelMessage(
            role="tool",
            content=result.output,
            tool_call_id=result.call_id
        )

        # 8. 将工具消息追加到历史消息列表
        messages.append(tool_message)

if __name__ == "__main__":

    # 注册工具
    registry = {
        "search_notes": search_notes
    }

    # 创建初始用户消息
    messages = [
        ModelMessage(
            role="user",
            content="帮我查一下 Python 的笔记"
        )
    ]

    # 启动 Agent
    messages, answer = run_agent(
        messages,
        scripted_model,
        registry
    )

    # 打印完整消息记录
    print("========== 消息记录 ==========")

    for message in messages:
        print(message)

    # 打印最终答案
    print("========== 最终答案 ==========")
    print(answer)

