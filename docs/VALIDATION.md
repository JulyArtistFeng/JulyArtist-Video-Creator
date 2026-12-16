# 可复核验收记录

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

人工回执、作品指标、故障注入与模型合同测试使用测试夹具，未发生真实投稿、真实账号数据读取或收费推理。没有用样本测试代替真实市场验证。尚需有权分析的真实热门作品、离线模型服务、跨镜头身份评测、首个账号的授权发布及多轮真实快照，才能确认完整运营目标。

## 在线验证与镜头复核

可用 `python -m july --config examples/public.json verify` 独立探测示例订阅与三张来源卡。该命令不生成视频、不调用推理模型、不创建生产任务。仅输出时间、站点、条数、匹配状态和正文摘要值。核验的是引文是否存在，并未自动证明每条口播都正确。动态发现配置只验证订阅，文章证据在实际生成时核验。

[公开源可用性](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/workflows/sources.yml) 与离线回归检查分开运行。第三方网站变动会导致在线检查失败，需核对原文、网络和访问许可。禁止为消除错误而伪造证据。新版样片包还包含 shot-analysis.json，记录对各成片再次测量的切点、画面变化和音频活动。此处分析的是项目自己的结果，不代表平台热度。
