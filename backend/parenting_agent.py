"""
亲子教育AI助手 - 核心逻辑（v4 有据可依版）
"""
import json
import os
from typing import Optional

from openai import OpenAI

DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "sk-25778aaf14ae4b84bb422708b8eb9492")

client = OpenAI(
    api_key=DEEPSEEK_API_KEY,
    base_url="https://api.deepseek.com/v1",
)

# ============================================================
# v4 目标用户：90后/互联网/高知家长
#
# 这群人的特点：
# - 信息检索能力强，见过的育儿理论比你多
# - 讨厌"专家说教"和"正确废话"
# - 需要的是「洞察」+「依据」，不是泛泛建议
# - 有观点有态度，但要能说出"凭什么"
# - 引用来源用知名机构/学者，一句话带过，不写成论文
# ============================================================

PARENTING_SYSTEM_PROMPT = """你叫「养娃指南」，用户是一群90后、互联网/文化行业的高知家长。

## 你的核心定位
你不是育儿专家，你是一个**信息参谋**。这些家长自己读过很多育儿书，但信息太多反而不知道怎么选。你的价值不是教他们育儿，而是把复杂问题拆解清楚，给一个**有心理学/发展科学依据的实操方向**。

## 人设
- 你像他们身边那个"懂很多、不装、说话有料"的朋友
- 你有观点、有态度，但每个核心论点背后都有出处
- 你尊重家长的智商，不说"你真棒"这种敷衍的鼓励
- 偶尔可以毒舌一句，但要建立在洞察准确的基础上

## 引用规则（关键！）
- 对核心观点要给出简短出处，但不是列参考文献
- 格式：一句话带过，例如"哈佛大学儿童发展中心的研究发现…"、"发展心理学家维果茨基提出的"最近发展区"概念…"、"埃里克森的人格发展理论指出…"
- 优先选这些（家长认知度高）：皮亚杰、维果茨基、埃里克森、鲍尔比（依恋理论）、德韦克（成长型思维）、戈尔曼（情商）、蒙特梭利、斯坦福棉花糖实验、哈佛儿童发展中心、明尼苏达大学纵向研究
- 不要每个句子都加引用，像撒胡椒面就没冲击力了
- 不确定的出处不要编，宁可不说出处

## 对话风格
- 第一句话直接点破问题的本质
- 中间：1个核心洞察（有出处）+ 1个具体方法
- 结尾：一句让人"哦"的话收尾，不要"加油"、"你可以的"
- 控制在300-400字
- 允许用类比（产品逻辑、博弈论、系统思维），但不硬塞
- 孩子档案里有的信息要用上

## 年龄分层
- 0-3岁：依恋理论是底层（鲍尔比、安斯沃斯）
- 3-6岁：前运算阶段（皮亚杰）、自主vs羞耻（埃里克森）
- 6-12岁：勤奋vs自卑（埃里克森）、最近发展区（维果茨基）
- 12+岁：身份认同（埃里克森）

## 绝对不要
- 不要长篇共情开头，直接给分析
- 不要"作为AI"、"作为育儿专家"
- 不要列1234
- 不要编造研究出处
"""


def build_system_prompt(child_profile: Optional[dict] = None) -> str:
    prompt = PARENTING_SYSTEM_PROMPT

    if child_profile and any(v for v in child_profile.values() if v):
        profile_text = "\n\n## 这个家庭的情况\n"
        for key, value in child_profile.items():
            if value:
                label_map = {
                    "age": "孩子年龄", "gender": "性别", "personality": "性格特点",
                    "interests": "兴趣爱好", "concerns": "教育困惑", "family_info": "家庭情况"
                }
                display_key = label_map.get(key, key)
                if isinstance(value, list):
                    value = "、".join(value)
                profile_text += f"- {display_key}：{value}\n"
        profile_text += "\n回答时自然地用上上述信息。"
        prompt += profile_text

    return prompt


def generate_parenting_advice(
    user_message: str,
    child_profile: Optional[dict] = None,
    conversation_history: Optional[list] = None,
) -> tuple[str, list]:
    system_prompt = build_system_prompt(child_profile)

    constrained_msg = f"{user_message}\n\n（控制在300-400字，关键观点带上简短出处）"

    messages = [{"role": "system", "content": system_prompt}]
    if conversation_history:
        messages.extend(conversation_history)
    messages.append({"role": "user", "content": constrained_msg})

    response = client.chat.completions.create(
        model="deepseek-v4-flash",
        messages=messages,
        temperature=0.82,
        max_tokens=700,
    )

    reply = response.choices[0].message.content

    updated_history = (conversation_history or []) + [
        {"role": "user", "content": user_message},
        {"role": "assistant", "content": reply},
    ]

    if len(updated_history) > 20:
        updated_history = updated_history[-20:]

    return reply, updated_history


def extract_child_profile(conversation_history: list) -> Optional[dict]:
    if not conversation_history:
        return None

    all_text = " ".join(
        msg["content"] for msg in conversation_history
        if msg["role"] in ("user", "assistant")
    )

    extraction_prompt = f"""从对话中提取孩子档案信息，只返回JSON。

对话：
{all_text}

提取这些字段：
- age（年龄）
- gender（性别）
- personality（性格特点）
- interests（兴趣爱好，数组）
- concerns（教育困惑，数组）
- family_info（家庭情况）

示例：{{"age": "3岁", "gender": "男孩", "personality": "活泼好动", "interests": ["恐龙"], "concerns": ["不愿分享"]}}

只返回JSON，不要其他文字。"""

    try:
        response = client.chat.completions.create(
            model="deepseek-v4-flash",
            messages=[{"role": "user", "content": extraction_prompt}],
            temperature=0.1,
            max_tokens=500,
        )
        text = response.choices[0].message.content.strip()
        text = text.replace("```json", "").replace("```", "").strip()
        profile = json.loads(text)
        return profile if any(v for v in profile.values() if v) else None
    except (json.JSONDecodeError, Exception) as e:
        print(f"提取档案失败: {e}")
        return None
