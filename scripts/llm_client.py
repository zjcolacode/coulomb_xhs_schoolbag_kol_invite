"""
百炼 LLM 客户端（OpenAI 兼容协议，Coding Plan 套餐）。
使用 qwen3.6-plus 单次多模态调用：同时输入博主详情页文本 + 截图，
输出统一的结构化判断（是否含孩子 / 身高匹配 / 场景相关 / 各维度评分 / 推理依据）。

P0 优化：
- 截图压缩 (Pillow resize + JPEG)：减小 base64 体积，耗时大幅降低
- JSON Mode (response_format)：强约束输出结构，零解析失败
- 结果缓存 (data/llm_cache/<hash>.json)：复跑/调试零成本

接口：
- analyze_blogger_with_llm(text, screenshot_path, blogger_name, recent_titles, config) -> dict
  成功：返回完整 analysis dict，键与 analyzer 旧版同构
  失败：抛 RuntimeError，由调用方接住后走人工复核兜底
"""

import os
import re
import io
import json
import time
import base64
import hashlib
from pathlib import Path

from openai import OpenAI

try:
    from PIL import Image
except Exception:  # pragma: no cover
    Image = None


# Prompt 版本号：改动 SYSTEM_PROMPT/USER_PROMPT_TPL/输出结构时 +1，用于缓存失效
PROMPT_VERSION = "v2-2025-05"


# ===================== Prompt =====================

SYSTEM_PROMPT = """你是 Coulomb 库仑日本儿童护脊书包品牌方的 KOL 投放评估专家。
品牌投放目标：身高 120-140cm 的小学生（6-12 岁），笔记内容应出现孩子/亲子/学习/书包/上学等场景。

请综合博主的【详情页文本】【近期笔记标题】【详情页截图】三方信息，做出严谨判断：
1. 文本和标题用于判断博主内容方向和场景。
2. 截图用于观察孩子实际形象（年龄/身高线索：身高、对比物、学龄特征）。
3. 缺乏证据时请明确低置信度，不要瞎猜。

只输出 JSON，禁止任何说明文字、Markdown 代码围栏、前后缀。"""

USER_PROMPT_TPL = """博主昵称：{name}

【详情页文本】
{text}

【近期笔记标题】
{titles}

【截图】见 user 消息中的 image。

请输出如下结构 JSON（严格遵守键名与取值范围）：
{{
  "has_child": true/false,
  "scene_match": true/false,
  "height_match": true/false,
  "height_confidence": 0.0-1.0,
  "estimated_height_range": "如 110-120cm / 120-140cm / 140cm以上 / 不确定",
  "content_match_score": 0-22,
  "schoolbag_scene_score": 0-20,
  "height_match_score": 0-28,
  "evidence": "60字内中文，分别说明文本与截图的关键证据"
}}

只输出 JSON。"""


# ===================== 工具函数 =====================

def _build_client(config: dict) -> OpenAI:
    bailian_cfg = config.get("bailian", {}) or {}
    env_name = bailian_cfg.get("api_key_env", "BAILIAN_API_KEY")
    # 读取优先级：环境变量 > config.bailian.api_key（支持 config.local.yaml 覆盖）
    api_key = os.environ.get(env_name) or (bailian_cfg.get("api_key") or "").strip()
    if not api_key:
        raise RuntimeError(
            f"未找到百炼 API Key：环境变量 {env_name} 与 config.bailian.api_key 均为空，"
            f"请在 config.local.yaml 填入 bailian.api_key（推荐）或者 export {env_name}=<你的 API Key>"
        )
    base_url = bailian_cfg.get("base_url", "https://coding.dashscope.aliyuncs.com/v1")
    timeout = int(bailian_cfg.get("timeout_seconds", 180))
    return OpenAI(api_key=api_key, base_url=base_url, timeout=timeout)


def _extract_json(text: str) -> dict:
    if not text:
        raise ValueError("LLM 返回为空")
    s = text.strip()
    try:
        return json.loads(s)
    except Exception:
        pass
    s2 = re.sub(r"^```(?:json)?\s*|\s*```$", "", s, flags=re.MULTILINE).strip()
    try:
        return json.loads(s2)
    except Exception:
        pass
    m = re.search(r"\{[\s\S]*\}", s)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception as e:
            raise ValueError(f"JSON 解析失败：{e}，原文：{text[:200]}")
    raise ValueError(f"未找到 JSON 块，原文：{text[:200]}")


def _truncate(text: str, max_chars: int) -> str:
    if not text:
        return ""
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "...(已截断)"


def _image_to_data_url(path: str, max_size: int = 1024, quality: int = 85) -> tuple:
    """
    压缩截图为 JPEG 并返回 (data_url, raw_bytes_for_hash, size_info)。
    若 Pillow 不可用或压缩失败，回退原图。
    size_info 用于日志：(原始KB, 压缩后KB, 缩放后宽高)
    """
    p = Path(path)
    if not p.exists():
        raise RuntimeError(f"截图不存在：{path}")

    raw_bytes = p.read_bytes()
    raw_kb = len(raw_bytes) / 1024.0

    if Image is None:
        b64 = base64.b64encode(raw_bytes).decode("ascii")
        return f"data:image/png;base64,{b64}", raw_bytes, (raw_kb, raw_kb, "原图")

    try:
        img = Image.open(io.BytesIO(raw_bytes))
        # JPEG 不支持 alpha，转 RGB
        if img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGB")

        w, h = img.size
        if max(w, h) > max_size:
            ratio = max_size / float(max(w, h))
            new_size = (int(w * ratio), int(h * ratio))
            img = img.resize(new_size, Image.LANCZOS)
        else:
            new_size = (w, h)

        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality, optimize=True)
        compressed = buf.getvalue()
        compressed_kb = len(compressed) / 1024.0
        b64 = base64.b64encode(compressed).decode("ascii")
        return (
            f"data:image/jpeg;base64,{b64}",
            compressed,
            (raw_kb, compressed_kb, f"{new_size[0]}x{new_size[1]}"),
        )
    except Exception as e:
        # 压缩失败回退原图
        print(f"  [LLM] 截图压缩失败，回退原图：{e}")
        b64 = base64.b64encode(raw_bytes).decode("ascii")
        return f"data:image/png;base64,{b64}", raw_bytes, (raw_kb, raw_kb, "原图(回退)")


# ===================== 缓存 =====================

def _cache_key(
    notes_text: str,
    recent_titles: list,
    blogger_name: str,
    image_bytes: bytes,
    model: str,
    prompt_version: str,
) -> str:
    """缓存键加入 model + prompt_version，避免 Prompt/模型变更后脓命中。"""
    h = hashlib.md5()
    h.update((model or "").encode("utf-8"))
    h.update(b"|")
    h.update((prompt_version or "").encode("utf-8"))
    h.update(b"|")
    h.update((blogger_name or "").encode("utf-8"))
    h.update(b"|")
    h.update((notes_text or "").encode("utf-8"))
    h.update(b"|")
    h.update("\n".join(recent_titles or []).encode("utf-8"))
    h.update(b"|")
    h.update(hashlib.md5(image_bytes).digest())
    return h.hexdigest()


def _cache_load(cache_dir: Path, key: str):
    fp = cache_dir / f"{key}.json"
    if not fp.exists():
        return None
    try:
        return json.loads(fp.read_text(encoding="utf-8"))
    except Exception:
        return None


def _cache_save(cache_dir: Path, key: str, data: dict):
    cache_dir.mkdir(parents=True, exist_ok=True)
    fp = cache_dir / f"{key}.json"
    try:
        fp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        print(f"  [LLM] 缓存写入失败：{e}")


# ===================== 主入口 =====================

def analyze_blogger_with_llm(
    notes_text: str,
    screenshot_path: str,
    blogger_name: str,
    recent_titles: list,
    config: dict,
) -> dict:
    """用 qwen3.6-plus 做一次综合多模态分析。失败抛 RuntimeError。"""
    bailian_cfg = config.get("bailian", {}) or {}
    model = bailian_cfg.get("model", "qwen3.6-plus")
    max_chars = int(bailian_cfg.get("max_text_chars", 4000))
    img_max_size = int(bailian_cfg.get("image_max_size", 1024))
    img_quality = int(bailian_cfg.get("image_quality", 85))
    use_json_mode = bool(bailian_cfg.get("enable_json_mode", True))
    use_cache = bool(bailian_cfg.get("enable_cache", True))
    cache_dir_name = bailian_cfg.get("cache_dir", "data/llm_cache")

    project_root = Path(__file__).resolve().parents[1]
    cache_dir = (project_root / cache_dir_name).resolve()

    # 1. 压缩截图
    image_url, image_bytes, size_info = _image_to_data_url(
        screenshot_path, max_size=img_max_size, quality=img_quality
    )
    raw_kb, compressed_kb, dims = size_info
    print(
        f"  [LLM] 截图压缩：{raw_kb:.0f}KB → {compressed_kb:.0f}KB "
        f"({dims}, 压缩率 {100 - compressed_kb / max(raw_kb, 0.01) * 100:.0f}%)"
    )

    # 2. 缓存命中检查
    if use_cache:
        key = _cache_key(
            notes_text, recent_titles, blogger_name, image_bytes,
            model=model, prompt_version=PROMPT_VERSION,
        )
        hit = _cache_load(cache_dir, key)
        if hit is not None:
            print(f"  [LLM] 缓存命中，跳过 API 调用（{blogger_name}）")
            return hit

    # 3. 构建请求
    user_text = USER_PROMPT_TPL.format(
        name=blogger_name,
        text=_truncate(notes_text or "", max_chars),
        titles="\n".join(recent_titles or []) or "（无）",
    )

    print(f"  [LLM] {model} 综合多模态分析（{blogger_name}）...")
    t0 = time.time()

    create_kwargs = dict(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": image_url}},
                    {"type": "text", "text": user_text},
                ],
            },
        ],
        temperature=0.2,
    )
    if use_json_mode:
        create_kwargs["response_format"] = {"type": "json_object"}

    client = _build_client(config)
    max_retries = int(bailian_cfg.get("max_retries", 2))
    resp = None
    last_err = None

    for attempt in range(max_retries + 1):
        try:
            resp = client.chat.completions.create(**create_kwargs)
            break
        except Exception as e:
            msg = str(e)
            last_err = e

            # JSON Mode 不支持 → 不重试，直接回退一次
            if use_json_mode and ("response_format" in msg or "json_object" in msg.lower()):
                print(f"  [LLM] JSON Mode 不被支持，回退普通模式：{msg[:120]}")
                create_kwargs.pop("response_format", None)
                use_json_mode = False
                try:
                    resp = client.chat.completions.create(**create_kwargs)
                    break
                except Exception as e2:
                    raise RuntimeError(f"{model} 调用异常：{e2}")

            # 可重试路径：timeout / 连接问题 / 5xx
            transient = any(k in msg.lower() for k in [
                "timeout", "timed out", "connection", "connect error",
                "502", "503", "504", "429",
            ])
            if attempt < max_retries and transient:
                wait = 2 ** attempt
                print(f"  [LLM] 第 {attempt + 1} 次调用失败（{msg[:80]}），{wait}s 后重试...")
                time.sleep(wait)
                continue

            raise RuntimeError(f"{model} 调用异常：{e}")

    if resp is None:
        raise RuntimeError(f"{model} 调用失败：{last_err}")

    elapsed = time.time() - t0

    try:
        content = resp.choices[0].message.content
    except Exception as e:
        raise RuntimeError(f"{model} 输出解析失败：{e}")

    raw = _extract_json(content)

    # 4. 标准化输出
    result = {
        "has_child": bool(raw.get("has_child", False)),
        "height_match": bool(raw.get("height_match", False)),
        "height_confidence": float(raw.get("height_confidence", 0) or 0),
        "estimated_height_range": str(raw.get("estimated_height_range", "未知")),
        "content_match_score": int(raw.get("content_match_score", 0) or 0),
        "height_match_score": int(raw.get("height_match_score", 0) or 0),
        "schoolbag_scene_score": int(raw.get("schoolbag_scene_score", 0) or 0),
        "evidence": str(raw.get("evidence", "") or ""),
        "_llm_raw": raw,
        "_llm_elapsed_s": round(elapsed, 2),
    }

    print(
        f"  [LLM] 完成（{elapsed:.1f}s）：has_child={result['has_child']} "
        f"height_match={result['height_match']}({result['height_confidence']:.2f}) "
        f"内容={result['content_match_score']}/22 "
        f"场景={result['schoolbag_scene_score']}/20 "
        f"身高={result['height_match_score']}/28"
    )

    # 5. 写入缓存
    if use_cache:
        _cache_save(cache_dir, key, result)

    return result
