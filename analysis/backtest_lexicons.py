# -*- coding: utf-8 -*-
"""历史回测 · 冻结主题词典（docs/05 §三 判分规则的组成部分）

冻结时间: 2026-07-10（以本文件首次 git commit 时间戳为准）
规则: 验证执行时禁止改动本词典; 任何改动使该次验证作废。
设计原则: 词典必须同时覆盖"预测主题"与"合理的竞争性备选主题",
让预测在公平的主题池里竞争 Top5, 防止"词典只含预测主题"的自证偏误。
"""

# ── 视频门铃品类（Part A: 电池门铃回测; Part B-1: Video Doorbell S4 验证共用） ──
DOORBELL_THEMES = {
    "通知延迟/人已走":      r"notification.{0,30}(delay\w*|late|slow)|by the time|already (gone|left|walked)|delayed (alert|notification)|takes (too long|forever)|missed the (person|delivery|package)|too late",
    "电池续航":             r"battery (die\w*|drain\w*|last\w*|life|only)|recharge|charge (it )?(every|weekly|constantly)|weeks? (not|instead of) months|died (in|after)",
    "侦测误报/漏报":        r"false (alert|alarm|notification|trigger)|didn'?t (detect|record|catch|pick up)|missed (motion|event|someone)|motion (detection|sensor).{0,30}(bad|poor|useless|miss)|too sensitive|not sensitive",
    "连接/中枢稳定性":      r"offline|disconnect\w*|drops? (the )?(wifi|connection|signal)|homebase.{0,40}(offline|lost|drop|issue)|lose\w* connection|unresponsive|won'?t (re)?connect",
    "订阅/云费用预期摩擦":  r"subscription|monthly fee|cloud (storage|fee)|paywall|have to pay|no (monthly )?fees?.{0,40}(but|lie|false)|charge for storage",
    "画质/夜视落差":        r"night vision|blurry|grainy|video quality|picture quality|pixelated|fish.?eye|wash(ed)? out",
    "安装/角度":            r"install\w*|mount\w*|wedge|angle|doorframe|chime.{0,30}(wir\w*|compat\w*)|drill",
    "App 体验":             r"app (is )?(crash\w*|slow|buggy|terrible|awful)|log ?in|freezes|glitch\w*",
    "客服/保修":            r"customer (service|support)|warranty|refund|return\w*|replace\w*|rma",
    "价格/不值":            r"expensive|overpriced|not worth|waste of money|for (this|the) price",
    "追踪/变焦异常":        r"track\w*.{0,30}(wrong|fail\w*|jerky|random)|zoom\w*.{0,30}(random|constant|jerky|wrong)|follows? (the )?(cat|dog|car|tree)",  # S4 特有预测
    "中枢代际兼容":         r"homebase (2|3|s\d+).{0,40}(not compatible|doesn'?t work|need|require)|which homebase|old homebase",
}

# ── 智能锁品类（Part B-2: Smart Lock E40 验证用） ──
SMARTLOCK_THEMES = {
    "人脸识别失败":     r"face (recognition|unlock|id).{0,40}(fail\w*|doesn'?t|won'?t|slow|inconsistent)|doesn'?t recognize|stand\w* (there|in front)|(sun|back)light.{0,30}(face|recogni)",
    "电池续航":         r"battery (die\w*|drain\w*|last\w*|life|only)|recharge|charge (it )?every|died (in|after)|low battery",
    "安装适配":         r"install\w*|door (thickness|too (thick|thin))|deadbolt|latch|doesn'?t fit|drill|misalign\w*|strike plate",
    "人脸数据隐私":     r"privacy|face (data|scan).{0,40}(stored|cloud|where)|biometric.{0,30}(data|concern)|creepy",
    "多用户/访客管理":  r"(family|guest|user|member).{0,40}(add\w*|regist\w*|manag\w*).{0,40}(hard|confus\w*|fail\w*|can'?t)|guest code|multiple (users|faces)",
    "解锁速度/噪音":    r"slow to (unlock|open)|takes? (second|forever|too long) to unlock|motor (nois\w*|loud)|grind\w*",
    "App/联网":         r"app (is )?(crash\w*|slow|buggy)|wifi|offline|disconnect\w*|bluetooth.{0,30}(drop|fail)",
    "自动上锁异常":     r"auto.?lock.{0,40}(fail\w*|didn'?t|won'?t|random)|left (the door )?unlocked|locked (me|us) out",
    "指纹/键盘备用方式": r"fingerprint.{0,30}(fail\w*|doesn'?t|won'?t)|keypad.{0,30}(fail\w*|unresponsive|stuck)|code doesn'?t",
    "客服/保修":        r"customer (service|support)|warranty|refund|return\w*|replace\w*",
    "价格/不值":        r"expensive|overpriced|not worth|waste of money",
    "做工/耐候":        r"cheap (plastic|feel)|flimsy|rust\w*|weather\w*.{0,30}(damage|fail)|stopped working (in|after).{0,20}(rain|winter|cold|heat)",
}

# Part A 预测（docs/05 §一）到词典主题的映射——判分时逐条对照
PART_A_PREDICTIONS = ["通知延迟/人已走", "电池续航", "侦测误报/漏报", "连接/中枢稳定性", "订阅/云费用预期摩擦"]
PART_B_S4_PREDICTIONS = ["追踪/变焦异常", "通知延迟/人已走", "价格/不值", "中枢代际兼容", "画质/夜视落差"]
PART_B_E40_PREDICTIONS = ["人脸识别失败", "电池续航", "安装适配", "人脸数据隐私", "多用户/访客管理"]
