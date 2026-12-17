# 可复核验收记录

## v0.3.0 创意制片验收

Windows 本机运行 Python 3.12，开启 JULY_E2E 后 41 项测试通过。新增场景包含同站重复报道、过期观测、异常播放增量、脚本去重与否决、录音检查、分块边界上的切点。多方案编剧测试使用受控模型返回，仍需真实创作者在开放题材上检验模型产出。模拟数据不代表实际热度。

| 同一检测方法 | 旧金星讲解片 | 《借光》 |
| --- | --- | --- |
| 开场三秒平均相邻帧亮度差 | 1.633 | 9.169 |
| 估计镜头时长中位数 | 5.33 秒 | 2.50 秒 |
| 每十秒估计切换次数 | 1.78 | 3.64 |

测量对象为旧版约 28 秒的中文联测片和 Windows 输出的 16.5 秒《借光》。均用 20 Hz 灰度采样。新片 SHA-256 为 `6ff90e7689c1d3d3d94c4f063607bc4b91623318af2e908e4c16fd21bca3dbb5`。旧采样设置只检出新片的两个切点，更新后检出 1.75、4.25、6.90、9.15、11.25 和 14.00 秒。与设计时刻的偏差不超过 0.05 秒。此例不足以证明其他素材有同样的准确率。运动量和剪辑速度只能解释节奏差异，不能作为完播率预测。

独立检查解码后的开场眼灯、递出光核、花开、熄灭和重新亮起五个时刻。通过仅表示本片特定的色彩线索成立。故事理解、角色喜爱度和声音疲劳仍须盲看盲听。此版本未用抖音真实账号做投放或发布实验。

## v0.2.0 验收证据

以下链接分别指向产生证据的提交，最新代码请按 main 的 [Actions](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions) 查看。短期构建包会过期，代码和复现命令保留。运行成本仅覆盖可计量的外部 API。

| 检查 | 实际操作 | 可核对的结果 |
| --- | --- | --- |
| [回归与媒体](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/runs/49982703453) | 在 Ubuntu 启用 JULY_E2E 后执行单元、集成和端到端测试 | 当次 33 项通过，另生成三条月球片及逐片测量报告。后续又加入语音数字和误读拦截测试 |
| [Windows 启动](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/runs/49982703366) | Windows Server 2025、Python 3.12，预建虚拟环境，调用启动脚本 --check | 加载 CLI、工作台和本地素材测试等 9 项通过。未验证用户电脑上的中文 SAPI |
| [真实浏览器](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/runs/49982402391) | Chrome 打开临时本机服务，点击制作、读取成片时长、核准、登记模拟作品和指标、再次制作 | 1440 和 390 像素宽度，两个不同选题，首条常规叙事，次条结论前置。两次都实际渲染，第二条仍须人工确认。回执和表现数据仅为夹具 |
| [来源与文本模型](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/runs/49982402243) | 强制在线核对四颗行星的数据卡，要求 CPU 上的 Qwen 2.5 1.5B 提供问句，使用 eSpeak NG | 问句为“金星先过完一年吗？”，成片检测约 31 秒，外部接口费 0 分。模型只负责开场，未将数值交给模型猜测 |
| [独立中文回听](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/runs/49983231341) | 使用离线事实卡和程序正文，Kokoro 本地合成，混音编码后由 Paraformer 逐镜识别 | 720 × 1280、24 fps、H.264/AAC，容器约 29.96 秒。六镜通过，225、243、18、117 四个阿拉伯数字的读法均匹配。存在同音字识别差异，逐镜字符错误率最高为 0.1667 |
| [公开实片](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/runs/49982130216) | 临时下载 NASA/JPL-Caltech 公开教育参考片，全片解码分析 | [测量记录](mars-study.json) 含来源、原片摘要、时长、候选切点与音频活动，不含原始画面或音频 |

上述神经配音版 MP4 的 SHA-256 为 `0c3016a2b816b179111526c5abad01b0054d818e084495e1c11b9ba5ee39aad6`。可用 `ffprobe -v error -show_streams -show_format 文件名.mp4` 查看精确流时长。qa.json 的时长来自 8 Hz 采样，允许与封装时长略有差异。

### 一次真实的镜头研究

[NASA 的毅力号火星着陆片](https://science.nasa.gov/svs/perseverance-rovers-descent-and-touchdown-on-mars/) 约 205.03 秒。开场三秒的音频活动率约 86.7%，画面变化均值为 3.094。中段对应 65.7% 和 5.041。11.8 至 12.8 秒出现约一秒的低亮度、低音量区段，随后画面变化增大。198.6 秒后进入尾段，最后三秒接近静止和无声。

本次按 5 Hz 取样，估计切点为 11.8、12.8、27.6、198.6 秒。分屏中的局部镜头变化不一定会被检测。平台传播版与下载版未做逐帧同一性验证，未将另一版本的播放量归入这份报告。未获得评论样本或逐字转录，因此不推测观众心理、口播文本和互动效果。可据此提出实验问题，例如开场先用声音给线索、随后呈现运动证据，是否比全程密集剪切更便于理解。需要账号实测才能回答。

## v0.1.0 首次完整流水线

[代码版本 4605a32](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/commit/4605a323c50e99b0b8fc2e3eb5c540a4c464217a) · [Linux 运行记录](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/runs/49885310378) · [该次审片包](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/runs/49885310378/artifacts/17039318692)

17 项测试通过，包括完整渲染和模拟人工回执。三件真实媒体产物均进入 review。使用 Ubuntu、Python 3.12、Noto CJK、espeak-ng 和 FFmpeg。工作流记录中的三条结果如下。

| 选题 | 画幅与帧率 | 采样视频时长 | 解码音频时长 |
| --- | --- | --- | --- |
| spin | 720 × 1280 · 24 fps | 19.125 秒 | 19.136 秒 |
| phase | 720 × 1280 · 24 fps | 15.125 秒 | 15.168 秒 |
| tilt | 720 × 1280 · 24 fps | 16.750 秒 | 16.768 秒 |

该次 ZIP 的 SHA-256 为 `95e95671f121062644efe3969c269d1eb2ca328ce8f925f4854a830bcccd718b`。样片包定期过期，可以在工作流页重新构建。不同系统的语音、字体与编码版本会产生不同文件哈希和时长。上表只代表链接所指运行。后续提交的检测结果请查对应提交的检查页。

## 自行复核

Linux 设置 `export JULY_E2E=1`，Windows PowerShell 设置 `$env:JULY_E2E='1'`，随后执行 `python -m unittest discover -v`。未开启该变量时会跳过真实渲染测试。CI 开启此变量。默认分支构建还会额外运行三次制作并上传审核用产物。

人工回执、作品指标、故障注入与模型合同测试使用测试夹具，未发生真实投稿、真实账号数据读取或收费推理。没有用样本测试代替真实市场验证。当时未完成的模型与授权参考片测试在后续版本单独验证。

## 在线验证与镜头复核

可用 `python -m july --config examples/public.json verify` 独立探测示例订阅与三张来源卡。该命令不生成视频、不调用推理模型、不创建生产任务。仅输出时间、站点、条数、匹配状态和正文摘要值。核验的是引文是否存在，并未自动证明每条口播都正确。动态发现配置只验证订阅，文章证据在实际生成时核验。

[公开源可用性](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/workflows/sources.yml) 与离线回归检查分开运行。第三方网站变动会导致在线检查失败，需核对原文、网络和访问许可。禁止为消除错误而伪造证据。新版样片包还包含 shot-analysis.json，记录对各成片再次测量的切点、画面变化和音频活动。此处分析的是项目自己的结果，不代表平台热度。
