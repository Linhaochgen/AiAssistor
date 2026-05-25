"""
DeepSeek LLM 对话模块 - 支持 function calling（codewhale 工具）
"""
import json
import threading
from typing import Generator, List, Dict, Optional, Any

from openai import OpenAI

from src.config import config
from src.utils import logger
from src.tools import TOOLS, execute_tool


class DeepSeekLLM:
    """DeepSeek 大模型对话客户端（支持 function calling）"""

    MAX_HISTORY = 20

    def __init__(self):
        self._client: Optional[OpenAI] = None
        self._conversation_history: List[Dict[str, Any]] = []
        self._lock = threading.Lock()

    @property
    def client(self) -> OpenAI:
        if self._client is None:
            api_key = config.get("deepseek", "api_key", default="")
            base_url = config.get("deepseek", "base_url", default="https://api.deepseek.com")
            self._client = OpenAI(api_key=api_key, base_url=base_url)
        return self._client

    @property
    def system_prompt(self) -> str:
        base = config.get("deepseek", "system_prompt",
                          default="你是一个友好的桌面AI助手。")
        tool_prompt = (
            "\n\n你有以下工具可用（通过函数调用）：\n"
            "- read_file: 读取工作区文件\n"
            "- list_dir: 列出目录内容\n"
            "- grep_files: 搜索代码/文本\n"
            "- file_search: 按名称搜索文件\n"
            "- exec_shell: 执行只读 shell 命令\n"
            "- write_file: 创建或覆写文件\n\n"
            "工作区根目录: 当前项目文件夹\n"
            "当用户要求查看代码、搜索文件、执行命令时，请使用工具。"
        )
        return base + tool_prompt

    def _build_messages(self, user_message: str,
                        tools: List[Dict] = None) -> List[Dict[str, Any]]:
        messages = [{"role": "system", "content": self.system_prompt}]
        with self._lock:
            # 清理历史中的 reasoning_content（避免回传问题）
            clean_history = []
            for m in self._conversation_history:
                clean_m = {"role": m["role"], "content": m.get("content", "")}
                if "tool_calls" in m:
                    clean_m["tool_calls"] = m["tool_calls"]
                if m["role"] == "tool":
                    clean_m["tool_call_id"] = m.get("tool_call_id", "")
                clean_history.append(clean_m)
            messages.extend(clean_history)
        messages.append({"role": "user", "content": user_message})
        return messages

    def _trim_history(self):
        if len(self._conversation_history) > self.MAX_HISTORY:
            self._conversation_history = self._conversation_history[-self.MAX_HISTORY:]

    def chat(self, message: str) -> str:
        """同步对话（无工具）"""
        model = config.get("deepseek", "model", default="deepseek-chat")
        max_tokens = config.get("deepseek", "max_tokens", default=1024)
        temperature = config.get("deepseek", "temperature", default=0.7)

        messages = self._build_messages(message)
        response = self.client.chat.completions.create(
            model=model, messages=messages,
            max_tokens=max_tokens, temperature=temperature,
            stream=False,
        )
        reply = response.choices[0].message.content

        with self._lock:
            self._conversation_history.append({"role": "user", "content": message})
            self._conversation_history.append({"role": "assistant", "content": reply})
            self._trim_history()
        return reply

    def chat_stream(self, message: str) -> Generator[str, None, None]:
        """流式对话（无工具），逐步返回回复片段"""
        model = config.get("deepseek", "model", default="deepseek-chat")
        max_tokens = config.get("deepseek", "max_tokens", default=1024)
        temperature = config.get("deepseek", "temperature", default=0.7)

        messages = self._build_messages(message)
        full_reply = ""

        try:
            stream = self.client.chat.completions.create(
                model=model, messages=messages,
                max_tokens=max_tokens, temperature=temperature,
                stream=True,
            )
            for chunk in stream:
                if chunk.choices[0].delta.content:
                    text = chunk.choices[0].delta.content
                    full_reply += text
                    yield text
        except Exception as e:
            logger.error(f"DeepSeek API 流式失败: {e}")
            try:
                reply = self.chat(message)
                yield reply[len(full_reply):]
                full_reply = reply
            except Exception as e2:
                logger.error(f"降级也失败: {e2}")
                raise

        with self._lock:
            self._conversation_history.append({"role": "user", "content": message})
            self._conversation_history.append({"role": "assistant", "content": full_reply})
            self._trim_history()

    # ============================================================
    # Function Calling 对话
    # ============================================================

    def chat_with_tools(self, message: str,
                        on_tool_call: callable = None) -> Generator[str, None, None]:
        """
        带工具调用的对话。
        on_tool_call(name, args) -> 可选回调
        """
        model = config.get("deepseek", "model", default="deepseek-chat")
        max_tokens = config.get("deepseek", "max_tokens", default=1024)
        temperature = config.get("deepseek", "temperature", default=0.7)

        messages = self._build_messages(message, tools=TOOLS)
        full_response = ""
        max_tool_rounds = 5

        for _ in range(max_tool_rounds):
            try:
                response = self.client.chat.completions.create(
                    model=model,
                    messages=messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    tools=TOOLS,
                    tool_choice="auto",
                    extra_body={"thinking": {"type": "disabled"}},
                )
            except Exception as e:
                logger.error(f"API 调用失败: {e}")
                yield f"\n[API 错误: {e}]"
                break

            choice = response.choices[0]
            msg = choice.message

            if msg.tool_calls:
                tool_results = []
                for tool_call in msg.tool_calls:
                    func_name = tool_call.function.name
                    try:
                        func_args = json.loads(tool_call.function.arguments)
                    except json.JSONDecodeError:
                        func_args = {}
                    if on_tool_call:
                        on_tool_call(func_name, func_args)
                    result = execute_tool(func_name, func_args)
                    logger.info(f"工具 {func_name} -> {len(result)} 字符")
                    tool_results.append((tool_call.id, func_name, result))

                # 追加 assistant 工具调用消息
                assistant_msg = {
                    "role": "assistant",
                    "content": msg.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments,
                            },
                        }
                        for tc in msg.tool_calls
                    ],
                }
                messages.append(assistant_msg)

                # 追加工具结果
                for tool_id, name, result in tool_results:
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_id,
                        "content": result[:8000],
                    })
                continue

            # 最终回复
            if msg.content:
                full_response = msg.content
                yield full_response
            break

        # 保存对话历史（不保存 thinking 内容）
        with self._lock:
            self._conversation_history.append({"role": "user", "content": message})
            self._conversation_history.append({"role": "assistant", "content": full_response})
            self._trim_history()

    def clear_history(self):
        with self._lock:
            self._conversation_history.clear()
        logger.info("对话历史已清除")

    def get_history(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._conversation_history)


llm = DeepSeekLLM()
