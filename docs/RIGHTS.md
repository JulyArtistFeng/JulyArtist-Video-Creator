# 使用范围与第三方权利

## 抖音第一阶段

核对日期为 2026-12-17。正式接入前还需要按应用类型、最新规范和实际获批权限复核。

- [移动及网站应用能力使用规范](https://developer.open-douyin.com/docs/resource/zh-CN/dop/operation-standard/platform-capabilities/usage-spec) 限定代发用于企业内部或签约账号内容管理。实时或预设发布均需用户操作，明确展示内容和目标账号并允许用户选择。项目只提供人工交付。
- [上传视频](https://developer.open-douyin.com/docs/resource/zh-CN/dop/develop/openapi/video-management/douyin/create-video/upload-video) 与 [创建视频](https://developer.open-douyin.com/docs/resource/zh-CN/dop/develop/openapi/video-management/douyin/create-video/video-create) 是两个阶段，需申请 video.create.bind 且取得用户授权。上传文件获得的视频标识不代表创建作品。创建后仍要经过平台审核。
- [授权说明](https://developer.open-douyin.com/docs/resource/zh-CN/dop/develop/sdk/mobile-app/permission/overall-permission) 与 [数据权限调整公告](https://developer.open-douyin.com/forum/bulletin/post/672d828be9f6234d658c8dd2) 说明能力按场景授权。部分热榜权限停止申请并分批回收。没有接入非官方热榜接口或绕过授权。只导入本人的汇总统计，不公开用户数据。
- 用户需核对 AI 生成内容声明、素材许可、账号规则、署名和平台审核结果。片内说明不能代替平台要求的申报操作。

## 依赖与版权

本仓库原创部分由项目维护方保留权利，未随附通用商业再许可。第三方程序通过包管理器或本机安装，仓库不打包第三方二进制、字体、声音模型、工作流、新闻正文或参考视频。再分发环境时应核对实际安装版本的许可证并保留随附版权与许可文本。

| 项目 | 用途及说明 |
| --- | --- |
| [NumPy](https://numpy.org/doc/stable/license.html)、[Pillow](https://pillow.readthedocs.io/en/stable/about.html#license) | 数值与图像处理，分别查看 BSD 和 HPND 等随包声明 |
| [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg)、[FFmpeg](https://ffmpeg.org/legal.html) | Python 封装与编码进程分开核查，FFmpeg 的许可证取决于构建选项。含 libx264 的版本需特别核实 GPL 相关义务 |
| [eSpeak NG](https://github.com/espeak-ng/espeak-ng)、[Piper](https://github.com/OHF-Voice/piper1-gpl)、系统语音及字体 | 程序许可、声音权重和输出使用条件分别核查，不默认获得商用音色授权 |
| [Ollama](https://github.com/ollama/ollama)、[ComfyUI](https://github.com/Comfy-Org/ComfyUI) | 可选本地独立服务。模型、插件、参考图、训练素材和生成结果分别核查 |
| [NASA 天文问答](https://science.nasa.gov/skywatching/faq/)、[月食说明](https://science.nasa.gov/moon/eclipses/) | 仅用于示例事实证据，月面、地球、星空和轨道由程序绘制。无需下载其影像，无官方背书 |

## 科普数据、参考片及可选模型

- [JPL 行星参数表](https://ssd.jpl.nasa.gov/planets/phys_par.html) 和 [NASA Science](https://science.nasa.gov/solar-system/planets/) 为行星周期计算提供数值。逐星页面收录在 worlds.json。程序重新绘制动画，不使用 NASA 图像做品牌标识。
- [火星着陆测量对象](https://science.nasa.gov/svs/perseverance-rovers-descent-and-touchdown-on-mars/) 署名 NASA/JPL-Caltech。只作公开科学教育素材的技术分析。参考 [NASA 媒体使用说明](https://www.nasa.gov/nasa-brand-center/images-and-media/) 和来源页的第三方标记。参考片不随本项目发布，也不进入成片。分析许可和再发布权各自判断。
- [Qwen 2.5 1.5B](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) 和 [Kokoro 1.1 中文](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh) 请查上游模型卡与 Apache 2.0 条款。下载的量化包、音色与词典还需核对各自声明。仓库未分发模型权重。
- [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) 用于本地合成和回听，[Paraformer 中文识别模型](https://huggingface.co/csukuangfj/sherpa-onnx-paraformer-zh-small-2024-03-09) 用于技术测试。识别模型、训练数据和运行库可能有不同使用条件。商用前请确认具体版本的可用范围。可选工作流仅下载本次测试所需的公开资源，使用 GitHub 托管的标准运行器，未使用付费模型服务。

请在本地保留授权凭据。licensed 标志仅记录操作者的声明，哈希只验证文件一致性。未经许可的素材不得进入发布流程。
