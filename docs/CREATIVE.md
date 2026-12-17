# 创意制片 · 0.3.0

当前目标是让陌生观众愿意停下来看，并能听懂或看懂结尾。发布仍由用户操作。自动经营与变现暂缓。以下是两条不同的验证路线。

## 短片《借光》

原创角色是一台橙壳、单天线、三格电芯的巡夜机器人。角色各镜头共用一套几何模型，眼灯由青变金是剧情事件。没有调用收费服务。局部高光、镜面反射、城市散景、雨丝和颗粒均由程序计算。动作和曲目是为本片写的，当前还不能把任意文案自动变成同质量的三维片。

| 秒 | 镜头和声音 | 观众应能回答的问题 |
| --- | --- | --- |
| 0–1.75 | 胸灯微距拉开，三次衰减警报 | 它还剩多少电 |
| 1.75–4.25 | 低机位横移，视线落到垂下的花苞 | 它看见了什么 |
| 4.25–6.90 | 手掌跟拍，发光的电芯离开机体 | 它给出了什么 |
| 6.90–9.10 | 花蕊近景，花瓣分层展开 | 光产生了什么变化 |
| 9.10–11.25 | 反打面罩，失速滑音和短暂停顿 | 它付出了什么代价 |
| 11.25–14 | 全景保留双方位置，光点逆向返回 | 谁做出了回应 |
| 14–16.5 | 金色眼灯近景，开头动机变成和弦 | 结尾如何改变对开头的理解 |

在项目根目录用 Python 3.12 执行。仅使用可信的本地编译产物。Windows 编译可参考 [构建工作流](../.github/workflows/lens.yml)。不需要安装完整三维软件。

```bash
python -m pip install ".[film]"
# Linux
cc -std=c11 -O3 -ffast-math -shared -fPIC july/lens.c -lm -o lens.so
python -m july.short --lib ./lens.so --output studio/light
```

```powershell
python -m pip install ".[film]" ziglang==0.13.0
python -m ziglang cc -shared -O3 -ffast-math july/lens.c -o lens.dll
python -m july.short --lib lens.dll --output studio/light
```

输出目录必须不存在。独立短片命令不写入原科普队列。默认 720 × 1280、24 fps。可用 --width 1080。成片附封面、七镜图、分镜、技术报告与发布草稿。首轮用静音盲看，询问观众看到的代价和转折，再开声音判断是否刺耳。qa.json 里的颜色检查只对本剧情设定有效，无法证明角色演技、审美或传播效果。

## 热点研究与竞品拆解

配置 observations 指向有权使用的 JSON 数组，每项包含 type（trend、demand、competitor）、source（来源或作品链接）、title、observed_at（观测 Unix 秒）。可增加同一平台同一作品的 previous_at、previous_views 和 views，计算两次观测间的每小时播放增量。间隔限 5 分钟至 24 小时。只保留最新记录，默认 48 小时过期，权重每 12 小时减半。来自同站点的重复报道仅计最高权重。没有两次观测便不推算增速。标题匹配仍依赖关键词，得分不是爆款概率。

1. 在频道配置设置 feeds、focus、observations，运行 `python -m july --config local/channel.json research`。需要真实信号时开启 require_signals，禁止无匹配时把常青内容冒充热点。
2. 对有分析许可的片源运行 `python -m july analyze local/reference.mp4 --transcript local/transcript.txt`。查看 technique 的首三秒运动比、切点密度、静音段、疑问和转折句。句式及转折词是启发式定位，请回看实际时间线。缺转录时不猜旁白。完整生产中，还能从 references 中的匿名 comments 汇总问题。
3. 以 [动态发现配置](../examples/discovery.json) 为基础，或提供授权题库。设置 pitch_room 为 true，配置本地文字模型和足够的授权镜头。三次提案分别尝试结果前置、观众猜测、先展示代价。过滤长句照搬、未在证据中出现的数字、重复开场和缺失运镜的方案。至少两份合格才进入另一次模型审稿，允许全部否决。审稿默认复用本地模型，不保证模型之间独立。writer.json 保存开头备选与决策理由。被选中的运镜交给视觉导演。已有实拍不会自动改变摄影机位置，声音动机是制作提示，需另审执行结果。
4. 先检查首三秒，再看末句是否兑现问题。对同一主题只改变开场，使用同口径实际表现验证。判断选择是否有效前不能把公开视频的总播放量解释为某个镜头的功劳。

## 人声与审片

先运行 `python -m july --config local/channel.json audition local/listen-01`。内置候选为本地 Kokoro、Piper、SAPI 和 eSpeak，具体取决于 voices 和本机安装。仅对可用声音生成试听。每个目录含原始 v0.wav、处理后 listen.wav，主目录含高频帧占比和削波记录。系统声音建议只用来对时。正式制作选定音色后仅配置这一项，防止降级。voice_mastering 默认关闭，开启后应用高通、齿音衰减、均衡与压缩。如高频帧占比增加则回退。指标不等于自然度。可叠加 verify_speech 做回听。

已有录音时只设 voices 为 ["recorded"]，用环境变量 JULY_NARRATION 指向私有 JSON，含 licensed 布尔授权、credit 署名、clips 数组。每段含相对清单路径 file、对应完整台词 line 和文件 sha256。授权需覆盖实际用途。语句、文件或数量不符就停产。该功能用于有权使用的真人录音，不进行声音克隆。

## 试验边界

热门视频的公开标题、来源和历史计数只可作为研究线索。未取得许可时不下载、搬运或替换原片。当前版本没有实时抖音全站榜单，也没有声称已验证实际完播率。可选依赖 OpenCV 用于图像处理，按照安装包的 Apache 2.0 与随附第三方声明使用。Zig 仅用于编译，不随项目分发。
