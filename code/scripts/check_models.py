"""模型探测与连通性验证：python -m scripts.check_models

配置 code/.env 后运行，输出端点、探测到的模型与自动选择结果。
"""
from intelligence import llm_client
from intelligence.llm_client import LLMUnavailable


def main() -> None:
    print("== 预设国内厂商 ==")
    from config import PRESET_PROVIDERS
    for p in PRESET_PROVIDERS:
        print(f"- {p['label']}: {p['base_url']}")
        print(f"    对话模型: {', '.join(p['chat_models'])}")

    print("\n== 当前端点探测 ==")
    try:
        base, key, provider = llm_client.resolve_endpoint()
        print(f"端点: {base}")
        if provider:
            print(f"预设厂商: {provider['label']}")
        remote = llm_client.list_remote_models()
        print(f"探测到 {len(remote)} 个模型: {remote}")
        print(f"自动选择对话模型: {llm_client.pick_chat_model()}")
        emb = llm_client.pick_embedding_model()
        print(f"自动选择嵌入模型: {emb or '无（RAG 将使用本地向量）'}")
    except LLMUnavailable as exc:
        print(f"暂不可用（系统将自动运行离线模式）: {exc}")


if __name__ == "__main__":
    main()
