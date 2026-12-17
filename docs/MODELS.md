# 研究、素材与本地模型

## 月球与开放题材的生产方式

1. **内置制作。** 使用 [离线配置](../examples/offline.json) 和 [内容卡](../july/catalog.json)。预先撰写的口播，程序轨道动画和程序配乐，无需模型。打开 verify_online 可要求重新下载原文匹配引文。
2. **授权素材。** 复制内容卡到 local/topics.json，配置 catalog 指向该文件。每个选题需要新的 id、series、hook、title、tags、question、claim、source、quote 及 4 至 12 个 shots。每镜设 scene 为 clip，填写 line、label、camera、file、licensed、credit、sha256。licensed 仅在许可已确认时设为 true。路径相对执行目录，使用绝对路径更稳定。外部选题必须在线匹配原文，视频时长需覆盖口播和留白。素材裁为竖屏，原声会替换。缺少 file 时先匹配素材库，再尝试本地视频生成服务。
3. **动态发现。** 按 [发现示例](../examples/discovery.json) 配置 feeds 和 article_hosts。只接受直接返回 UTF-8 的可信 HTTPS 地址，无查询参数或跳转。focus 过滤标题。选取最多三篇未使用文章，读取前 12000 字符，由模型提取证据、提案与镜头。只从授权白名单正文提取内容，模型不能指定素材路径。选中后再核对原文，证据不符停产。需要 Ollama 和足够的授权素材，或能生成相应视频的本地工作流。示例中的订阅地址及模型需按本机实测调整，没有合格的新文章时会停产。

## 分析参考作品

```bash
python -m july analyze local/reference.mp4 --transcript local/transcript.txt
```

独立分析只测量前 180 秒，默认按 20 fps 采样，历史火星参考片测试固定 5 fps。切点为局部变化估计，可能漏掉渐变或快速剪切。转录文件使用纯文本。把下面条目放进本地配置的 references 数组，才会在生产时影响研究与写作。

```json
{
  "file": "local/reference.mp4",
  "transcript": "local/transcript.txt",
  "comments": ["观众提出的匿名问题？"],
  "analysis_rights": true,
  "source": "替换为有权分析的原始作品标识"
}
```

传入前自行核对许可。可附 audience 字段记录真实表现与采样日期，代码不会把播放量猜成爆款标签。无转录时不推断脚本。没有批量下载抖音作品或采集私人评论的功能。

## 推理和声音

- 将 models 设置为本机已安装的 Ollama 文本模型名数组。按顺序尝试，返回 JSON，口播每镜 3 至 32 字。require_model 为 true 时不接受预写稿降级。vision_models 另设支持图像的审片模型名，读取最终成片逐镜头图、证据和分镜，非通过或存在问题会拦截。
- 服务只访问 127.0.0.1:11434。按 [Ollama 说明](https://docs.ollama.com/faq) 在服务启动前设置 OLLAMA_NO_CLOUD=1 并重启服务。确认本机服务不转发远端后再在制作进程设置 JULY_TRUST_LOCAL=1。不要配置远程别名。
- voices 是有序候选，支持 piper、sapi、espeak、kokoro、custom。Piper 需 piper 可执行文件和 JULY_PIPER_MODEL 指向已获许可的 ONNX 文件。sapi 需要 Windows 简体中文语音，espeak 需要 espeak-ng 及 cmn。custom 使用下节声音工作流。

## 可选的 ComfyUI 本地服务

服务地址固定 127.0.0.1:8188。按[服务路由文档](https://docs.comfy.org/development/comfyui-server/comms_routes)对接 prompt、history 和 view。只运行已审核的本地工作流。模型下载和安装另行安排，本项目不自动下载权重、不调用付费云节点。

将能独立运行的 API 格式工作流包装为本地 JSON 文件。下表列出包装字段，节点编号取自你实际导出的工作流。

| 字段 | 填法 |
| --- | --- |
| graph | 导出的完整 API 图对象，不能使用编辑器布局 JSON |
| input_node、field | 接收提示词的节点 ID 与输入字段，field 默认 text |
| output_node | 保存实际成品的节点 ID，需在历史结果返回 output 类型文件 |
| seconds_node、seconds_field | 可选，接收秒数的节点与字段，仅视频、配乐使用。按帧数工作的图需在图内换算 |

用 JULY_GRAPH_VIDEO、JULY_GRAPH_IMAGE、JULY_GRAPH_MUSIC、JULY_GRAPH_VOICE 分别指向包装文件。一个变量可用系统路径分隔符列出多个候选。图像仅生成封面底图，model_cover 和 model_music 默认关闭。图像不能充当整段视频。片段不足时不会自动冻结最后一帧。推荐先在 ComfyUI 内手工运行一条，确认输出格式、许可、推理耗时、可用显存和无网络费用。

## 成本与边界

budget_cents 是每条视频的外部接口预算上限，单位为分。所有内置适配器只接受零报价。预算调高也不会解锁付费接口。程序记录调用与失败，无法计量外部进程私下产生的账单、电费、设备折旧、人工或已购模型。工作流的节点名检查只是辅助，无法证明第三方插件绝对离线。仅对已审查并隔离外网的服务打开信任开关。不要将凭证传入配置、订阅 URL 或图文件。

## 行星数据驱动的制作

```bash
python -m july --config examples/observatory.json run
python -m july --config examples/observatory.json run --topic orbit_mars
python -m july --config examples/observatory-live.json verify
```

离线模式读取 [行星数值卡](../july/worlds.json)。上线复核模式比对 JPL 表格和 NASA Science 行星页面，保存原文摘要及计算依据。verify 不需要模型。live 的 run 要求本机 Ollama 已安装 qwen2.5:1.5b、已设置 JULY_TRUST_LOCAL=1，并有 espeak-ng 中文音色。请按上面的本机隔离步骤配置。模型只写开场，合同不合格时有限次改写。日期、时长、圈数、镜头和结论由程序依据数据生成。对照图是时间和轨道的示意，非真实比例。火星和木星的内圈表示全年累计自转进度，避免过快闪动。

题目编号为 orbit_venus、orbit_mercury、orbit_mars、orbit_jupiter。设置 score_only 为 true 可选配乐与字幕，不使用配音。这个选项必须显式开启，语音模型失败不会自动切换静音模式。单片最高 120 秒，需要重新测试时在 run 后加 --repeat。建议将演练与正式数据分目录保存。

## 自动选择授权镜头

把 asset_pool 设为私有清单路径，例如 local/clips/manifest.json。清单中视频路径相对清单目录，限制在该目录内。每条记录采用下列格式，示例故意保持未授权状态。

```json
[
  {
    "file": "arm.mp4",
    "tags": ["机械臂", "抓取"],
    "licensed": false,
    "credit": "按许可填写真实署名",
    "sha256": "替换为实际文件的 SHA-256"
  }
]
```

可选 expires_at 为许可失效的 Unix 秒。Windows 使用 `Get-FileHash local/clips/arm.mp4 -Algorithm SHA256` 后转为小写。Linux 使用 `sha256sum local/clips/arm.mp4`。授权覆盖所需使用范围后再设 licensed 为 true。来源许可和商业权利需要人核对。

固定 file 优先。其他 clip 镜头按运镜、标签和口播的关键词匹配素材。每条素材分析前 180 秒，选择时长足够且运动连续的区间。跨镜头优先提高覆盖率，再比较命中标签和动态质量。素材池按文件摘要去重，最多 500 条，外部片段按中心裁切。未匹配镜头转交配置好的视频模型，无模型则终止。production.json 记录绑定的镜头、标签和偏移。过期素材在制作与人工通过时拦截，实际投稿时还需确认剩余授权。

## 订阅与拆片

max_age_hours 可设 1 至 8760，启用后丢弃无有效日期、过期的订阅记录。0 表示不设最大年龄。不同订阅按链接或标题去重，明显晚于本机时间的记录被丢弃。有效日期对应的额外排序权重每 24 小时减半。订阅和手动导入均须遵守来源授权。公开订阅代表选题线索，不能据此认定抖音热榜排名。

分析报告包含开场三秒、主体和最后三秒的帧间灰度差、音频活动率及 RMS 电平。无音轨时返回空值。片段长度由候选切点估计，变化剧烈的连续镜头和分屏容易导致误判。可用 `python -m tools.study_mars` 单独运行公开教育参考片分析，需系统 ffprobe、网络和约 300 MB 可用临时空间。仅保留汇总测量，详见[实测报告](mars-study.json)。

## 可选的本地神经配音与回听

按 [Kokoro 多语言 1.1 模型包说明](https://k2-fsa.github.io/sherpa/onnx/tts/all/Chinese-English/kokoro-multi-lang-v1_1.html) 及 [Paraformer 识别包说明](https://k2-fsa.github.io/sherpa/onnx/pretrained_models/offline-paraformer/index.html) 核对模型许可。确认后在本机执行 `python -m pip install sherpa-onnx==2.0.4`。分别下载 [Kokoro](https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-multi-lang-v1_1.tar.bz2) 和 [Paraformer](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-paraformer-zh-small-2024-03-09.tar.bz2)，解压到 local/ 下，保留每个模型目录结构及许可证。仅使用可信的本地文件。

```powershell
$env:JULY_KOKORO_DIR = (Resolve-Path local/kokoro-multi-lang-v1_1).Path
$env:JULY_PARAFORMER_DIR = (Resolve-Path local/sherpa-onnx-paraformer-zh-small-2024-03-09).Path
python -m july --root studio/voice --config examples/voice.json run
```

Linux 使用 export 设置同名变量。发音人编号通过 JULY_KOKORO_SID 选择，默认 41，针对上述版本。合成时把阿拉伯数值按普通数量读法展开，保留原字幕。编号、年份、单位、专名和多音字请另行核对。verify_speech 为 true 时直接识别最终音轨，qa.json 中 speech 保存各镜识别结果、字符错误率和疑似漏读数字。复审失败会尝试降低配乐重新混音，仍不合格则拦截。不要为了过检而修改实测报告。

### 将研究、编剧、声音接在一起

[production.json](../examples/production.json) 启用七日公开订阅、行星在线比对、强制 Qwen 开场、Kokoro 及成片回听。需同时具备上述本地服务和语音模型，使用 `python -m july --root studio/production --config examples/production.json run`。查 trend.json 的实际收录条数和 strategy.json 的匹配证据。无匹配时允许按栏目方向选常青题。只有明确要求当期选题必须符合信号时才设置 require_signals 为 true。已核对资料不保证作品热门。

[完整语音验证工作流](../.github/workflows/voice.yml) 记录两个模型包的 SHA-256，校验通过才解压。请在本机依同一摘要验证。若上游替换模型包，应先复核许可和变更，再决定是否更新摘要。
