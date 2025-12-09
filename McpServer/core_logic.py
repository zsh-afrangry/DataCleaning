import pymongo
import datetime
from bson import ObjectId
from bson.errors import InvalidId

# --- 数据库配置 ---
MONGO_URI = "mongodb://localhost:27017/"
DB_NAME = "task_master_db"
COLLECTION_NAME = "tasks"

def get_collection():
    """获取数据库集合连接"""
    try:
        client = pymongo.MongoClient(MONGO_URI, serverSelectionTimeoutMS=2000)
        # 触发一次连接检查
        client.server_info()
        db = client[DB_NAME]
        return db[COLLECTION_NAME]
    except Exception as e:
        print(f"❌ 数据库连接失败: {e}")
        return None


# ================= CRUD 核心逻辑 =================

# 1. CREATE (增)
def create_task(title: str, description: str, priority: str = "普通") -> str:
    coll = get_collection()
    if coll is None: return "数据库未连接"

    doc = {
        "title": title,
        "description": description,
        "priority": priority,  # 优先级：高/中/低
        "status": "待办",  # 状态：待办/进行中/已完成
        "created_at": datetime.datetime.now()
    }

    result = coll.insert_one(doc)
    # 返回 ID 给模型，方便它后续操作
    return f"✅ 任务已创建！ID: {str(result.inserted_id)}"


# 2. READ (查)
def search_tasks(keyword: str = None, status: str = None) -> str:
    coll = get_collection()
    if coll is None: return "数据库未连接"

    # 构建查询条件
    query = {}
    if keyword:
        query["$or"] = [
            {"title": {"$regex": keyword, "$options": "i"}},
            {"description": {"$regex": keyword, "$options": "i"}}
        ]
    if status:
        query["status"] = status

    # 查询并按时间倒序
    tasks = list(coll.find(query).sort("created_at", -1).limit(10))

    if not tasks:
        return "📭 没有找到符合条件的任务。"

    # 格式化输出 (这是给模型看的，必须包含 ID)
    result_text = f"找到 {len(tasks)} 个任务：\n"
    for t in tasks:
        # 注意：这里必须把 ObjectId 转成字符串显示
        t_id = str(t['_id'])
        result_text += f"🆔 ID: {t_id}\n"
        result_text += f"📌 标题: {t.get('title')} [{t.get('priority')}]\n"
        result_text += f"📝 详情: {t.get('description')}\n"
        result_text += f"📊 状态: {t.get('status')}\n"
        result_text += "---\n"

    return result_text


# 3. UPDATE (改)
def update_task_status(task_id: str, new_status: str) -> str:
    coll = get_collection()
    if coll is None: return "数据库未连接"

    try:
        # 关键点：将字符串 ID 转回 ObjectId
        obj_id = ObjectId(task_id)
    except InvalidId:
        return "❌ 错误：提供的 ID 格式不正确。"

    result = coll.update_one(
        {"_id": obj_id},
        {"$set": {"status": new_status, "updated_at": datetime.datetime.now()}}
    )

    if result.matched_count == 0:
        return f"未找到 ID 为 {task_id} 的任务。"

    return f"✅ 更新成功！任务状态已变更为: {new_status}"


# 4. DELETE (删)
def delete_task(task_id: str) -> str:
    coll = get_collection()
    if coll is None: return "数据库未连接"

    try:
        obj_id = ObjectId(task_id)
    except InvalidId:
        return "❌ 错误：提供的 ID 格式不正确。"

    result = coll.delete_one({"_id": obj_id})

    if result.deleted_count == 0:
        return f"未找到 ID 为 {task_id} 的任务，无法删除。"

    return "🗑️ 任务已删除。"