"""生成演示数据：账号、课程、示例资料并建立索引。

运行：
    python -m src.seed          # 首次生成（已有数据会跳过）
    python -m src.seed --force  # 清空后重建
"""
import sys
from pathlib import Path

from src.common.db import DEFAULT_DB_PATH, connect
from src.governance import auth
from src.kb import service

DEMO_DIR = DEFAULT_DB_PATH.parent / "demo_materials"

MATERIALS = {
    "第01讲-梯度消失与激活函数.md": (
        "# 第 1 讲 梯度消失与激活函数\n\n"
        "在深度神经网络中，反向传播算法会逐层计算梯度。当网络层数较深时，"
        "梯度在反向传播过程中会不断变小，这种现象称为梯度消失。\n\n"
        "梯度消失会导致浅层网络的参数几乎无法更新，训练变得非常缓慢。"
        "常用的缓解方法有三种：第一是使用 ReLU 激活函数，它在正区间导数恒为 1，"
        "可以减缓梯度衰减；第二是使用残差连接（ResNet），通过跳跃连接让梯度直接回传；"
        "第三是合理的权重初始化，例如 Xavier 初始化与 He 初始化。\n\n"
        "与梯度消失相对的是梯度爆炸，即梯度在传播中变得过大，通常使用梯度裁剪来解决。"
    ),
    "第02讲-卷积神经网络.md": (
        "# 第 2 讲 卷积神经网络\n\n"
        "卷积神经网络（CNN）是一类专门处理图像数据的神经网络。"
        "它主要由卷积层、池化层和全连接层组成。\n\n"
        "卷积层使用卷积核在输入上滑动，提取局部特征；池化层用于降低特征图的空间尺寸，"
        "常见的有最大池化和平均池化。\n\n"
        "与全连接网络相比，卷积神经网络具有局部连接和权值共享的特点，"
        "因此参数量更少，更适合处理图像分类等任务。"
    ),
    "第03讲-反向传播与优化器.md": (
        "# 第 3 讲 反向传播与优化器\n\n"
        "反向传播算法利用链式法则，从输出层向输入层逐层计算损失函数对参数的梯度。\n\n"
        "梯度下降是最基础的优化方法，参数沿梯度反方向更新。"
        "实际训练中常用小批量随机梯度下降（SGD）。\n\n"
        "为了加快收敛，出现了多种优化器：动量法（Momentum）可以加速收敛并减小震荡；"
        "AdaGrad 为每个参数自适应调整学习率；Adam 结合了动量与自适应学习率，"
        "是目前使用最广泛的优化器之一。"
    ),
}


def build_demo(force=False):
    if force and DEFAULT_DB_PATH.exists():
        DEFAULT_DB_PATH.unlink()
    conn = connect()

    if conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"] > 0:
        print("数据库中已有数据，跳过（加 --force 可清空重建）")
        return

    teacher_id = auth.create_user(conn, "teacher1", "123456", "teacher", "王老师")
    student_id = auth.create_user(conn, "student1", "123456", "student", "学生甲")
    auth.create_user(conn, "student2", "123456", "student", "学生乙")
    auth.create_user(conn, "admin", "123456", "admin", "系统管理员")

    course_id = service.create_course(conn, "CS101", "深度学习基础", teacher_id)
    service.add_member(conn, course_id, student_id)
    conn.execute(
        "INSERT OR IGNORE INTO course_members(course_id, user_id) VALUES (?, ?)",
        (course_id, 3),
    )
    conn.commit()

    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    for filename, content in MATERIALS.items():
        path = DEMO_DIR / filename
        path.write_text(content, encoding="utf-8")
        _, status, err = service.upload_material(conn, course_id, path, uploader_id=teacher_id)
        print("资料 %s → %s%s" % (filename, status, ("（%s）" % err) if err else ""))

    service.set_kb_status(conn, course_id, "启用")
    conn.close()

    print()
    print("演示数据已生成：")
    print("  课程：CS101 深度学习基础（知识库已启用）")
    print("  账号：teacher1 / 123456（教师）  student1 / 123456（学生）  admin / 123456（管理员）")
    print("  资料目录：%s" % DEMO_DIR)


if __name__ == "__main__":
    build_demo(force="--force" in sys.argv)
