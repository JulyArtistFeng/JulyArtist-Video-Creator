# JulyArtist-Video-Creator

[![Production checks](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/workflows/checks.yml/badge.svg)](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/workflows/checks.yml)
[![Studio](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/workflows/studio.yml/badge.svg)](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/workflows/studio.yml)
[![Windows](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/workflows/windows.yml/badge.svg)](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/workflows/windows.yml)

**七月制片室 · v0.7.0 广告导演实验版**

**广告导演室**　Windows 双击 `start-atelier.cmd`。选照片、写拍摄意图，用六种风格生成带时码的导演工作本。输入参考片可逐镜排查换角范围。纸杯分支可以直接渲染带音乐的三维试片，需要 C 编译器。其他商品和人物的生成需要本机模型，换角还需要动态遮罩。已测试三段眼部插镜，完整多人替换尚待验证。[安装、模型接线、示例与验收范围](docs/ATELIER.md)

**开始 P6**　Windows 双击 `start-experiments.cmd`，在独立工作区依次制作拍频、近邻投票和双车冲刺。默认无旁白，操作顺序由选题排序决定。[三条生产线、复现命令和评测范围](docs/P6.md) · [自动横评与原片](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/workflows/comparison.yml)

当前优先打磨商品质感、角色连续性、镜头语言、配音和审片。保留热点研究和开场对照。用户手动发布，长期经营与变现后置。

[观看《借光》工作流与审片包](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/workflows/film.yml) · [创意工作流、三维短片复现与配音试听](docs/CREATIVE.md)

《借光》可选七镜原版、八镜加拍版和[九镜抉择版](docs/DECISION.md)。九镜版在交出光核前加入收手和回望，先试拍三种表演，再复核成片中的眼神与声音停顿。加拍版用花苞垂下的近景解释机器人为何伸手。短片用角色动作和立体声音效讲故事，全片无对白。独立三维制片命令与现有科普工作台分开运行。开放题材可选三方案编剧与复审，需要本地模型和可用素材。已有七条科普样片用于回归检查，合成配音与技术质检均需人工听看。

为一个抖音账号准备选题、制作竖屏短片、审片和复盘。用户确定商业方向、配置可信信息源和可用素材，在工作台决定作品能否发布。系统把已登记的作品表现用于下一轮选题和编剧。任务编排、证据核查、原创狐狸宇航员、行星动画、配乐和质检逻辑由本项目实现。第三方软件、声音和模型保留各自的权利。

**目前最适合**　用一个原创科普栏目验证生产流程。离线可制作四条行星短片和三条月球短片，逐帧计算天体、角色和镜头运动。新题材可用授权素材库、白名单文章和本机模型。当前为本机单账号设计，无付费调用路径，不登录抖音。每次实际发布均由本人在官方客户端完成。

[部署与日常操作](docs/DEPLOY.md) · [制作方式与素材](docs/MODELS.md) · [15 项协作合同](docs/AGENTS.md) · [测试与实测证据](docs/VALIDATION.md) · [平台与许可](docs/RIGHTS.md)

**已有成片时**　打开工作台，点击「审自己的视频」。加入一条自己的短片和最多三条参考片，逐镜回看、定位音频问题、盲测两个开场并导出带时间的返工记录。可单独启动六声盲听，挑选音色后再用于下一条作品。[审片与配音操作指南](docs/ROOM.md)

**进度**　当前可完成单账号本地科普制作、独立三维短片、授权参考片测量、同组留存对照、可选本地多稿创作和人工审片。仍需验证真实抖音样本、开放题材的自动编导、持续的角色表演、中文发音和审美判断。现阶段不承诺爆款或同类产品排名。自动发布、长期经营和变现暂缓。

## 第一次使用

**Windows**　安装 Python 3.11 或更高版本，建议 3.12。下载 [main 源码 ZIP](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/archive/refs/heads/main.zip)，解压后双击 `start-studio.cmd`。首次运行需要联网安装 Python 包。程序在本地虚拟环境里安装依赖并打开浏览器。请保留命令窗口，关闭时按 Ctrl+C。默认是配乐字幕版，制作不需要 API Key、GPU 或语音模型。

**命令行**　在有中文字体和 Python 的机器上运行。Ubuntu 可先安装 ffmpeg 和 fonts-noto-cjk。生产数据默认写入当前目录的 studio/。

```bash
git clone https://github.com/JulyArtistFeng/JulyArtist-Video-Creator.git
cd JulyArtist-Video-Creator
python -m pip install .
python -m july --config examples/observatory.json studio --open
```

1. 在 [本机制片室](http://127.0.0.1:8765) 点「制作下一条」。第一期会把金星年、自转和平均太阳日放在一起比较。任务完成后检查分镜、字幕、声音、事实依据和质检结果。
2. 满意时核对素材权利和 AI 声明，勾选后通过并导出。成片在 `studio/任务号/delivery/`。有问题就退回。自动审片无法替人判断作品是否有趣、是否适合账号。
3. 上传至抖音官方客户端，核对账号、发布选项和声明并亲自确认。作品真实发布后再登记作品号。回填同一观察窗口的累计播放、点赞、评论、分享与完播率，查看「栏目复盘」。
4. 下次制作会跳过已做选题。栏目完播偏低且有足够样本时，行星系列会将结论前置并重排镜头。示例池用尽后会停下，请提供新题材或启用有证据约束的动态发现。

## 我该选哪条生产路线

| 场景 | 入口 | 额外要求 |
| --- | --- | --- |
| 《星际钟表店》四期 | [observatory.json](examples/observatory.json) | 配乐字幕，数据为离线快照。金星、水星、火星和木星的叙述随计算结果改变 |
| 行星在线复核与模型开场 | [observatory-live.json](examples/observatory-live.json) | NASA 与 JPL 资料、Ollama 本地模型、中文语音。模型写开场问句，数值正文由程序生成 |
| 本地中文神经配音与回听 | [voice.json](examples/voice.json) | 需另装本地合成、识别模型。先看[语音安装说明](docs/MODELS.md) |
| 研究、模型开场、神经配音与回听 | [production.json](examples/production.json) | 需同时准备上述本地模型和在线证据源。记录匹配到的真实信号，无匹配时允许常青题 |
| 月球观察室 | [offline.json](examples/offline.json) | 需中文语音。讲解同步自转、月相与月食 |
| 新的卡通 IP、AI 科技或奇闻选题 | [discovery.json](examples/discovery.json) 或自有选题库 | 配置合法来源、素材、模型和风格。素材不足或引文不符时停止 |
| 定时生产与复盘 | `studio --daily 09:00` | 保持服务运行。按本地日期去重。导入本人作品数据，逐条人工发布 |

可直接查看 [CPU 模型制片](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/workflows/model.yml)、[浏览器两轮实测](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/workflows/studio.yml) 和 [真实参考片的测量结果](docs/mars-study.json)。登录 GitHub 后在成功的 Actions 运行页下载 Artifacts。样片包保存 14 天，失效后可由仓库维护者重新运行。视频包解压后打开 index.html。

## 产品目标与当前阶段

一共六个阶段。**第 1、2 阶段的本地验收已通过，当前重点是第 3 阶段的开放选题。** 第 4 至 6 阶段已有可运行部分。真实账号的经营效果仍需现场验收。

| 阶段 | 验收目标 | 已验证与剩余工作 |
| --- | --- | --- |
| 1 · 工程底座 | 可核查、可重试、可控成本 | SQLite 事务、合同、审计、调度、零付费策略与 CI 已跑通 |
| 2 · 本地成片 | 从选题到可交付文件 | 已生成可播放动画、声音、字幕、封面、文案、分镜及技术质检包 |
| 3 · 自主创作 | 新来源、拆片、脚本与可用镜头 | 已测公开 RSS、火星着陆实片、行星双来源数据、CPU 模型开场及授权素材匹配。开放题材连续生产、真实抖音竞品与多来源语义核查待验 |
| 4 · 内容质量 | 稳定原创 IP、影视镜头、声音与叙事 | 已有统一角色、独立技术质检、有限返工和可选视觉复审。尚需真实生成镜头的跨镜头一致性、听感和人工盲评。示例定位为科普动画 |
| 5 · 抖音运营 | 合规发布、作品数据、策略回流 | 浏览器已实测人工导出、测试回执、数据登记和下一条改稿。未连接真实账号，未验证官方投稿或后台自动取数 |
| 6 · 持续改进 | 多轮真实数据驱动经营 | 两轮模拟反馈验证机制有效，仍需真实跨周样本、重复率、异常恢复、实际成本与收益评估 |

## 运营建议

先把一个栏目做好。把观众问题、趋势信号、参考片、可再用素材和事实依据分开管理。样片优先检查开头的可读性和结尾是否兑现承诺。完成一轮后只改变一个变量，保留同口径数据。没有数据时不推测平台偏好，单条样片无法证明涨粉和收入。成本账只覆盖程序能计量的外部接口费，另行核算设备、电费和人工。
