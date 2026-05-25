"""
codewhale 风格工具模块 - 给 AI 助手提供文件读写、搜索、shell 能力
"""
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List

from src.utils import logger

# 工作区根目录
WORKSPACE_ROOT = str(Path(__file__).parent.parent)


# ============================================================
# 工具定义（OpenAI function calling 格式）
# ============================================================

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "读取工作区中的文件内容。返回文件文本。",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "相对于工作区根目录的文件路径",
                    },
                    "max_lines": {
                        "type": "integer",
                        "description": "最多读取行数，默认 200",
                    },
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_dir",
            "description": "列出目录中的文件和子目录。",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "相对于工作区根目录的路径，默认为根目录",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "grep_files",
            "description": "在工作区文件中搜索正则表达式匹配。返回匹配行及上下文。",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "要搜索的正则表达式",
                    },
                    "path": {
                        "type": "string",
                        "description": "搜索目录（相对于工作区），默认根目录",
                    },
                    "include": {
                        "type": "string",
                        "description": "文件匹配模式，如 '*.py'",
                    },
                    "context_lines": {
                        "type": "integer",
                        "description": "匹配行前后的上下文行数，默认 2",
                    },
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "file_search",
            "description": "按文件名在工作区中搜索文件。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "文件名或部分路径",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "exec_shell",
            "description": "在工作区中执行 shell 命令。仅用于只读/非破坏性操作。返回 stdout 和 stderr。",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "要执行的命令",
                    },
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "在工作区中创建或覆写文件。",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "相对于工作区根目录的文件路径",
                    },
                    "content": {
                        "type": "string",
                        "description": "要写入的文件内容",
                    },
                },
                "required": ["path", "content"],
            },
        },
    },
]


# ============================================================
# 工具执行
# ============================================================

def _safe_path(rel_path: str) -> str:
    """将相对路径解析为绝对路径，并检查路径安全性"""
    if os.path.isabs(rel_path):
        full = rel_path
    else:
        full = os.path.normpath(os.path.join(WORKSPACE_ROOT, rel_path))
    # 安全检查：不允许访问工作区外的路径
    if not full.startswith(os.path.normpath(WORKSPACE_ROOT)):
        # 允许访问临时目录
        import tempfile
        if not full.startswith(tempfile.gettempdir()):
            raise ValueError(f"路径超出工作区: {full}")
    return full


def execute_tool(tool_name: str, arguments: Dict[str, Any]) -> str:
    """执行工具并返回结果字符串"""
    try:
        if tool_name == "read_file":
            return _read_file(**arguments)
        elif tool_name == "list_dir":
            return _list_dir(**arguments)
        elif tool_name == "grep_files":
            return _grep_files(**arguments)
        elif tool_name == "file_search":
            return _file_search(**arguments)
        elif tool_name == "exec_shell":
            return _exec_shell(**arguments)
        elif tool_name == "write_file":
            return _write_file(**arguments)
        else:
            return f"未知工具: {tool_name}"
    except Exception as e:
        logger.error(f"工具执行失败 [{tool_name}]: {e}")
        return f"错误: {e}"


def _read_file(path: str, max_lines: int = 200) -> str:
    full = _safe_path(path)
    if not os.path.isfile(full):
        return f"文件不存在: {path}"
    try:
        with open(full, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        if len(lines) > max_lines:
            result = "".join(lines[:max_lines])
            result += f"\n...(共 {len(lines)} 行，已截断至前 {max_lines} 行)"
            return result
        return "".join(lines)
    except Exception as e:
        return f"读取失败: {e}"


def _list_dir(path: str = ".") -> str:
    full = _safe_path(path) if path != "." else WORKSPACE_ROOT
    if not os.path.isdir(full):
        return f"目录不存在: {path}"
    try:
        items = os.listdir(full)
        lines = []
        for name in sorted(items):
            item_path = os.path.join(full, name)
            tag = "[D]" if os.path.isdir(item_path) else "[F]"
            lines.append(f"  {tag} {name}")
        return "\n".join(lines) if lines else "(空目录)"
    except Exception as e:
        return f"列出失败: {e}"


def _grep_files(pattern: str, path: str = ".", include: str = None,
                context_lines: int = 2) -> str:
    full_dir = _safe_path(path) if path != "." else WORKSPACE_ROOT
    if not os.path.isdir(full_dir):
        return f"目录不存在: {path}"

    results = []
    max_results = 50
    count = 0

    try:
        regex = re.compile(pattern, re.IGNORECASE)
    except re.error as e:
        return f"正则表达式错误: {e}"

    for root, dirs, files in os.walk(full_dir):
        # 跳过隐藏目录
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__pycache__"]
        for fname in files:
            if include and not fname.endswith(include.lstrip("*")):
                continue
            fpath = os.path.join(root, fname)
            try:
                with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                    file_lines = f.readlines()
            except Exception:
                continue

            for i, line in enumerate(file_lines):
                if regex.search(line):
                    start = max(0, i - context_lines)
                    end = min(len(file_lines), i + context_lines + 1)
                    rel = os.path.relpath(fpath, WORKSPACE_ROOT)
                    results.append(f"\n--- {rel}:{i + 1} ---")
                    for j in range(start, end):
                        prefix = ">" if j == i else " "
                        results.append(f"{prefix} {j + 1}: {line.rstrip()}" if j == i
                                       else f"  {j + 1}: {file_lines[j].rstrip()}")
                    count += 1
                    if count >= max_results:
                        results.append(f"\n(已截断，共 {count}+ 处匹配)")
                        return "\n".join(results)

    if not results:
        return f"未找到匹配: {pattern}"
    return "\n".join(results)


def _file_search(query: str) -> str:
    results = []
    max_results = 20
    query_lower = query.lower()

    for root, dirs, files in os.walk(WORKSPACE_ROOT):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__pycache__"]
        for name in files + dirs:
            if query_lower in name.lower():
                full_path = os.path.join(root, name)
                rel = os.path.relpath(full_path, WORKSPACE_ROOT)
                results.append(rel)
                if len(results) >= max_results:
                    return "\n".join(results)
    return "\n".join(results) if results else f"未找到: {query}"


def _exec_shell(command: str) -> str:
    # 安全检查：禁止危险命令
    dangerous = ["rm -rf", "format", "mkfs", "dd if=", "shutdown", "reboot",
                 ":(){ :|:& };:"]
    cmd_lower = command.lower()
    for d in dangerous:
        if d in cmd_lower:
            return f"已阻止危险命令: {d}"

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=WORKSPACE_ROOT,
        )
        output = result.stdout
        if result.stderr:
            output += "\n[STDERR]\n" + result.stderr
        if result.returncode != 0:
            output += f"\n(退出码: {result.returncode})"
        return output.strip()[:4000] if output.strip() else "(无输出)"
    except subprocess.TimeoutExpired:
        return "命令超时 (30s)"
    except Exception as e:
        return f"执行失败: {e}"


def _write_file(path: str, content: str) -> str:
    full = _safe_path(path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(content)
    return f"已写入: {path} ({len(content)} 字符)"
