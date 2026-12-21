"""RAG 记忆验证（开发辅助）。"""
from scripts.init_db import main as init
from tools.memory import build_memory, context_for, recall


def main() -> None:
    init(reset=True)
    for eid in (1, 9, 17):
        print(f"email {eid} 写入记忆块 = {build_memory(eid)}")
    print("召回[项目周报]:", recall("项目周报", 2))
    print("召回[项目周会]:", recall("项目周会", 2))
    print("上下文注入[报销]:\n" + context_for("报销", 2))


if __name__ == "__main__":
    main()
