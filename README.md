# JulyArtist-Video-Creator

[![Production checks](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/workflows/checks.yml/badge.svg)](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/workflows/checks.yml)

**一个人的抖音制片室 · v0.1.0 研发预览版**

给系统一个内容方向、可信来源和可用素材。它能研究候选题、写旁白、安排分镜、制作竖屏视频、检查成片，并把你登记的作品表现带入下一轮决策。编排器、内容合同、轨道动画、配乐程序和审片逻辑由本项目原创实现。第三方工具、声音和模型各自保留权利。

**现在可用**　单账号本地生产、人工确认交付和 CSV 数据复盘。开箱包含三条有来源的月球科普选题，无需在线模型即可验证完整媒体流程。开放题材的新脚本与镜头需要另配本地模型或有权使用的实拍素材。系统不会登录抖音、自动投稿或代替用户确认。

[查看测试与样片](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/workflows/checks.yml) · [部署和操作](docs/DEPLOY.md) · [模型与素材](docs/MODELS.md) · [工程合同](docs/AGENTS.md) · [验收记录](docs/VALIDATION.md) · [授权边界](docs/RIGHTS.md)

## 直接看结果

打开最近一次成功的 main 工作流，登录 GitHub 后下载 Artifacts 中的 **JulyArtist-review**。解压并打开 index.html，逐条播放，可查看封面、分镜、证据和检测结果。构建产物保留 14 天，可用 Run workflow 再生成。审核包无账号、无私有素材、无运营数据库。

| 短片 | 观众跟着看什么 |
| --- | --- |
| 月亮没在转？ | 对比固定方向与同步自转，追踪月球上的金点 |
| 月牙被谁咬了？ | 观察受光面随观察角度发生的变化 |
| 满月就有月食？ | 从侧面看月球如何错过或进入地球的影子 |

这是程序逐帧绘制的示意动画。轨道和尺度有意简化。系统语音可用于验证节奏，公开商用前要复核音色、发音与许可。没有把示例当成电影级短片或真实爆款。

## 五分钟上手

需要 Python 3.11+、中文字体和中文语音。推荐在独立虚拟环境中运行。Windows 可用中文 SAPI，Ubuntu 请先执行 `sudo apt-get install ffmpeg fonts-noto-cjk espeak-ng`。

```bash
git clone https://github.com/JulyArtistFeng/JulyArtist-Video-Creator.git
cd JulyArtist-Video-Creator
python -m pip install .
python -m july doctor
python -m july run
python -m july list
```

打开 **studio/index.html**。首次生产会生成 MP4、封面、SRT、文案、分镜、成本记录和质检报告。默认不重复已生产的选题。再运行两次可完成全系列。使用 `python -m july run --topic spin --repeat` 复测第一条。

想看需求怎样影响选题，可在独立目录执行下列命令。示例问题会优先选出月食选题，不对应任何真实用户或榜单。

```bash
python -m july --root studio/practice --config examples/feedback.json run
```

## 产品目标与当前阶段

共六个阶段，按验收条件跟踪。当前已通过 **阶段 2 的本地基线**，后续阶段有部分模块可运行。只有获得授权并跑通真实账号循环后才具备运营验收条件。

| 阶段 | 要达到的目标 | 当前证据与缺口 |
| --- | --- | --- |
| 1 · 工程底座 | 可追踪、可重试、控制预算 | 已跑通 SQLite 任务、合同校验、审计、零付费策略、测试与 CI |
| 2 · 本地生产 | 从候选池到可播放成片 | 已跑通三条原创示意动画、配音、音乐、字幕、封面与独立技术质检 |
| 3 · 自主创作 | 从新来源研究、拆片到新脚本和新素材 | 已实现 RSS/Atom、授权参考片分析、白名单文章、Ollama 和 ComfyUI 接口。待真实热门视频样本与本地模型联调、多来源交叉核查 |
| 4 · 质量验收 | 原创 IP、电影级镜头、声音和叙事稳定 | 已实现逐镜头指令、技术拦截、有限返工与可选视觉复审。待角色跨镜头验证、连续动作、听感和人工盲评 |
| 5 · 抖音运营 | 合规交付、作品数据、策略反馈 | 已实现审核包、人工回执、累计快照导入和策略更新。待首个授权账号真实发布与数据回流，未启用直发 |
| 6 · 持续改进 | 连续多轮自主经营 | 待验证跨周选题收益、重复率、异常恢复、实际总成本，再评估更多账号与平台 |

## 如何把它用好

- 先用一个栏目测试同一类观众每期最想解决的问题。把匿名需求、获准使用的参考片和可信事实来源分开维护。
- 审核时同时听旁白、看无声画面。第一镜要能看懂问题，最后一镜必须兑现承诺。模型发现问题或素材不足时允许停产。
- 先做小样，再开更贵的计算资源。当前版本没有付费调用路径。成本表只统计程序可计量的外部接口费。
- 每次发布后登记作品号，在相同观察窗口导入数据。先看完播和互动，再决定下一期只改变哪个变量。不能从一条数据推断涨粉或收入。
