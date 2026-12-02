#!/usr/bin/env python3
"""
=== ai-flavor-remover v3.0 · 中文网文AI味扫描与修复 ===
用法: python ai-flavor-scan.py <章节目录> [--fix]
--fix: 执行安全项修复（感叹号/时间定格/轻动作/踩雷词/对话标签冗余/破折号合并）
跑完 --fix 后必跑 format_text.py
v3.0 新增: 最毒句式/踩雷词/连接词/对话标签密度/心理词占比/诊断分级（多源聚合）
"""
import os, re, sys
from collections import Counter

BASE = sys.argv[1] if len(sys.argv) > 1 else "output"
FIX = "--fix" in sys.argv

files = sorted([f for f in os.listdir(BASE) if f.startswith("第") and f.endswith(".md") and "章" in f])

# ===== 特征模式（多源聚合）=====
PATTERNS = {
    # 最毒句式（只报告，不自动改——语境敏感）
    "不是A而是B": r"(?:不是|不仅|不只是)[^。，]{2,12}(?:而是|更是)",
    "带着_万能状语": r"，带着[^。，]{2,15}(?:的|地)[^。，]{0,10}",
    "他知道_认知告知": r"(?:他知道|她明白|他意识到|她意识到|他清楚)",
    "深吸一口气": r"深吸一口气",
    "眼中闪过一丝": r"(?:眼中|眼底|眸中)(?:闪过|掠过|闪过一丝)",
    "嘴角勾起一抹": r"嘴角勾起一抹",
    "心中涌起一股": r"(?:心中|心头)(?:涌起|泛起|升起)(?:一股|一阵)",
    "章末预告不知道的是": r"不知道的是[，,][^。]{4,25}",
    # 一级禁用词（替换性）
    "情态词(仿佛一丝一抹)": r"(仿佛|犹如|宛若|如同|一丝|一抹|些许|几分|隐约)",
    "动作词(缓缓不禁)": r"(缓缓|不禁|微微|轻轻|淡淡|深吸)",
    "表情词(眼中闪过)": r"(眼中闪过|嘴角勾起|眉头微皱|眉眼低垂|瞳孔微缩)",
    "心理词(心中一动)": r"(心中一动|心头一震|心下了然|心中暗道|心底泛起|不由得)",
    "判断词(不容置疑)": r"(不容置疑|不容置喙|不易察觉|显而易见|毫无疑问|不可否认)",
    "形容词(深邃凛冽)": r"(深邃|凛冽|冰冷|狡黠|闪烁着光芒)",
    "过渡词(不由自主)": r"(不由自主|情不自禁|自然而然)",
    # 踩雷词（自动删）
    "踩雷词(说白了本质上)": r"(说白了|本质上|换句话说|综上所述|总的来说|总而言之|值得注意的是|不难发现|毋庸置疑|不得不说的是|让我们来看看|坦率地说|客观来讲|众所周知)",
    # 连接词/填充词（自动删）
    "连接词(此外同时)": r"(此外|与此同时|需要指出的是|基于以上分析|由此可见|从某种意义上说|进一步来说)",
    # 标点
    "破折号": r"——",
    "感叹号连用": r"！！|？！|！！！",
    # 中文特有
    "时间定格(那一刻这一瞬)": r"(那一刻|这一瞬|那一瞬|这一刹那)",
    "表情程式化(目光一凝)": r"(目光一凝|瞳孔一缩|心头一紧|神色一凛|眼底一沉)",
    # 结构（只报告）
    "二元对比(不是而是)": r"不是[^。，]{2,12}，而是[^。，]{2,12}",
    "戏剧性碎片(X。就这样)": r"[^。]{2,10}。就这样。[^。]{2,10}",
    "升华句(这一刻他终于明白)": r"这一刻[，,][^。]{4,25}(?:明白|知道|懂)",
    # ===== v4.0 大师笔法描写层（深层去AI味）=====
    "说话标签(淡淡冷冷道)": r"(淡淡|冷冷|缓缓|轻轻)(?:道|说|开口|出声)",
    "情绪宣告(感到觉得+情绪)": r"(?:感到|觉得)(?:一阵|一股|无比|深深|前所未有的)?[^。\n，]{1,8}(?:愤怒|恐惧|悲哀|激动|紧张|震撼|绝望|心慌|酸楚|沉重|兴奋)",
    "心理直陈(心头一)": r"(?:心头|心中|心里|内心)(?:一|涌|泛|升|燃|沉|紧|冷|酸|凛|震)[^。\n]{0,6}",
    "表情程式化(眼神目光+adj)": r"(?:眼神|目光|眼底|眸中)(?:一)?(?:阴冷|锐利|复杂|深邃|冰冷|沉静|沉下来|沉了沉)",
    "空泛情绪(说不清难以言喻)": r"(?:一种)?(?:说不清|说不上|难以言喻|无法形容)[^。\n]{1,10}(?:感觉|情绪|滋味)",
    "环境直陈(气氛压抑)": r"(?:气氛|氛围|空气)\w{0,6}(?:压抑|沉重|阴冷|肃穆|凝重)",
    "虚假范围(从...到...再到)": r"从[^。]{2,8}到[^。]{2,8}再到",
}

# 自动修复规则（安全项）
FIX_RULES = [
    # 踩雷词/连接词删除
    (r"(说白了|本质上|换句话说|综上所述|总的来说|总而言之|值得注意的是|不难发现|毋庸置疑|不得不说的是|让我们来看看|坦率地说|客观来讲|众所周知|与此同时|需要指出的是|基于以上分析|由此可见|从某种意义上说|进一步来说)[，,]", ""),
    (r"(说白了|本质上|换句话说|综上所述|总的来说|总而言之|值得注意的是|不难发现|毋庸置疑|不得不说的是|让我们来看看|坦率地说|客观来讲|众所周知|与此同时|需要指出的是|基于以上分析|由此可见|从某种意义上说|进一步来说)", ""),
    # 对话标签冗余：语气中带着一丝X → 删
    (r"(?:语气|声音|语调)(?:中|里)?带着(?:一丝|一种|些许)[^。，]{0,8}[，,]?", ""),
    (r"(?:淡淡|冷冷|缓缓|轻轻)(?:说道|说道|问|开口|道)[，:：]", "说道"),
    (r"(?:沉默|顿了顿)[，,](?:片刻|半晌)[，,]", ""),
    # 感叹号连用
    (r"！！！", "！"),
    (r"！！", "！"),
    (r"？！", "？"),
    # 破折号前标点冗余
    (r"[，,。]——", ""),
]

def scan(body):
    stats = {}
    for name, pat in PATTERNS.items():
        stats[name] = len(re.findall(pat, body))
    # 对话标签密度
    tags = len(re.findall(r"[」\"][^。！？]{0,6}(?:说道|问道|笑道|喊道|沉声道|冷冷道|淡淡说|回答|应道|开口道)[「\"]", body))
    stats["对话标签(说道问道)"] = tags
    # 段落句数
    paras = [p for p in body.split("\n") if p.strip() and not p.strip().startswith("【")]
    avg_sents = sum(len(re.findall(r"[。！？]", p)) for p in paras) / max(1, len(paras))
    stats["平均段落句数"] = round(avg_sents, 1)
    return stats

def diagnose(stats, char_count):
    """5指标诊断分级"""
    per_k = char_count / 1000
    banned_used = sum(stats[k] for k in ["情态词(仿佛一丝一抹)", "动作词(缓缓不禁)", "表情词(眼中闪过)", "心理词(心中一动)", "判断词(不容置疑)", "形容词(深邃凛冽)", "过渡词(不由自主)"])
    density = banned_used / max(1, per_k)
    grades = []
    grades.append(("禁用词密度", density, 5, 6, 15))
    grades.append(("心理词占比", stats["心理词(心中一动)"] / max(1, char_count) * 100, 10, 10, 25))
    grades.append(("对话标签密度", stats["对话标签(说道问道)"] / max(1, char_count) * 100, 30, 30, 50))
    grades.append(("平均段落句数", stats["平均段落句数"], 3, 3, 5))
    worst = "轻度"
    for name, val, mild, mid, sev in grades:
        if val > sev:
            worst = "重度"
        elif val > mid and worst == "轻度":
            worst = "中度"
    return worst, grades

def fix(body):
    for pat, repl in FIX_RULES:
        body = re.sub(pat, repl, body)
    # 时间定格: 每章保留1处
    for kw in ["那一刻", "这一瞬", "那一瞬", "这一刹那"]:
        idxs = [m.start() for m in re.finditer(kw, body)]
        if len(idxs) > 1:
            for i in idxs[1:]:
                body = body[:i] + "这时" + body[i+len(kw):]
    # 轻动作: 每段≤1个（"微微|轻轻|缓缓"同段重复时替换后面的）
    out_lines = []
    for ln in body.split("\n"):
        if not ln.strip():
            out_lines.append(ln); continue
        cnt = len(re.findall(r"(微微|轻轻|缓缓)", ln))
        if cnt > 1:
            # 保留第一个，其余按场景替换
            first = True
            def repl_light(m):
                nonlocal first
                if first:
                    first = False
                    return m.group(0)
                return "又" if m.group(0) == "轻轻" else ("稍" if m.group(0) == "微微" else "")
            ln = re.sub(r"(微微|轻轻|缓缓)", repl_light, ln)
        out_lines.append(ln)
    body = "\n".join(out_lines)
    return body

print("=== AI味扫描 (v3.0 多源聚合) ===")
total = Counter()
dash_per_ch = []
grade_counts = Counter()
report_lines = []

for f in files:
    ch = int(re.match(r"第(\d+)章", f).group(1))
    t = open(os.path.join(BASE, f), encoding="utf-8").read()
    b = t[t.find("【正文】"):] if "【正文】" in t else t
    st = scan(b)
    dash_per_ch.append((ch, st["破折号"]))
    for k, v in st.items():
        total[k] += v
    # 诊断分级（仅正文，去【】行）
    body_only = "\n".join(l for l in b.split("\n") if not l.strip().startswith("【"))
    grade, grades = diagnose(st, len(body_only))
    grade_counts[grade] += 1
    if grade != "轻度":
        report_lines.append(f"  ch{ch:03d}: {grade} | " + " | ".join(f"{n}={v:.1f}" for n, v, _, _, _ in grades if v > 0))

print("\n=== 各特征命中 ===")
for k, v in total.most_common():
    print(f"  {k}: {v}")

print(f"\n=== 诊断分级 ===")
for g in ["轻度", "中度", "重度"]:
    print(f"  {g}: {grade_counts.get(g, 0)} 章")
if report_lines:
    print("\n非轻度章节:")
    for ln in report_lines:
        print(ln)

dash_chs = sorted(dash_per_ch, key=lambda x: -x[1])
print(f"\n破折号最多10章: {[(c,n) for c,n in dash_chs[:10]]}")
print(f"破折号中位: {sorted(n for _,n in dash_per_ch)[len(dash_per_ch)//2]}")

if FIX:
    print("\n=== 执行修复 ===")
    fix_stats = Counter()
    for f in files:
        t = open(os.path.join(BASE, f), encoding="utf-8").read()
        idx = t.find("【正文】")
        if idx < 0: continue
        pre, body = t[:idx+4], t[idx+4:]
        new_body = fix(body)
        if new_body != body:
            open(os.path.join(BASE, f), "w", encoding="utf-8").write(pre + new_body)
            fix_stats["changed"] += 1
    new_total = Counter()
    for f in files:
        t = open(os.path.join(BASE, f), encoding="utf-8").read()
        b = t[t.find("【正文】"):] if "【正文】" in t else t
        for k, v in scan(b).items():
            new_total[k] += v
    print(f"修改 {fix_stats['changed']} 章")
    print("修复后:")
    for k, v in new_total.most_common():
        orig = total[k]
        mark = " ✓" if v < orig else ""
        print(f"  {k}: {v} (原 {orig}){mark}")
    print("\n注意: 跑 format_text.py 联调")
