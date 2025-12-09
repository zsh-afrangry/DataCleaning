from mcp.server.fastmcp import FastMCP
import core_logic

# 初始化 Server
mcp = FastMCP("TaskMaster", dependencies=["pymongo"])

# ================= Tools (工具: 增删改查) =================

@mcp.tool()
def add_new_task(title: str, description: str, priority: str = "普通") -> str:
    """创建新任务。priority 可选: 高, 中, 普通"""
    return core_logic.create_task(title, description, priority)

@mcp.tool()
def find_tasks(keyword: str = "", status: str = "") -> str:
    """查询任务。支持按关键词(keyword)或状态(status)过滤。如果不传参数则列出最近任务。"""
    # 处理空字符串参数
    k = keyword if keyword else None
    s = status if status else None
    return core_logic.search_tasks(k, s)

@mcp.tool()
def update_status(task_id: str, status: str) -> str:
    """
    更新任务状态。
    Args:
        task_id: 任务的ID (24位字符串，通常先调用 find_tasks 获取)
        status: 新状态 (如: 进行中, 已完成, 待办)
    """
    return core_logic.update_task_status(task_id, status)

@mcp.tool()
def remove_task(task_id: str) -> str:
    """
    删除任务。
    Args:
        task_id: 任务的ID (必须精准提供)
    """
    return core_logic.delete_task(task_id)

# ================= Resources (资源: 全局视图) =================

@mcp.resource("task://all")
def view_all_tasks() -> str:
    """直接查看所有待办事项列表"""
    # 复用搜索逻辑，只查'待办'的，方便模型快速获取上下文
    return core_logic.search_tasks(status="待办")

# ================= 启动逻辑 (SSE模式) =================

if __name__ == "__main__":
    print("🚀 TaskMaster (MongoDB版) 正在启动...", flush=True)
    # 统一使用 8011 端口，避免冲突
    mcp.run(transport="sse")