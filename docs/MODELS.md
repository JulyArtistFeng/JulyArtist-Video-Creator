# 研究、素材与本地模型

## 三种生产方式

1. **内置制作。** 使用 [离线配置](../examples/offline.json) 和 [内容卡](../july/catalog.json)。预先撰写的口播，程序轨道动画和程序配乐，无需模型。打开 verify_online 可要求重新下载原文匹配引文。
2. **授权素材。** 复制内容卡到 local/topics.json，配置 catalog 指向该文件。每个选题需要新的 id、series、hook、title、tags、question、claim、source、quote 及 4 至 12 个 shots。每镜设 scene 为 clip，填写 line、label、camera、file、licensed、credit、sha256。licensed 仅在许可已确认时设为 true。路径相对执行目录，使用绝对路径更稳定。外部选题必须在线匹配原文，视频时长需覆盖口播和留白。素材裁为竖屏，原声会替换。缺少 file 时才使用本地视频生成服务。
3. **动态发现。** 按 [发现示例](../examples/discovery.json) 配置 feeds 和 article_hosts。只接受直接返回 UTF-8 的可信 HTTPS 地址，无查询参数或跳转。focus 过滤标题。选取最多三篇未使用文章，读取前 12000 字符，由模型提取证据、提案与镜头。只从授权白名单正文提取内容，模型不能指定素材路径。选中后再核对原文，证据不符停产。需要 Ollama 和可生成足够时长视频的本地工作流。示例中的订阅地址及模型需按本机实测调整，没有合格的新文章时会停产。

## 分析参考作品

```bash
python -m july analyze local/reference.mp4 --transcript local/transcript.txt
```

独立分析只测量前 180 秒，按 5 fps 采样。切点为局部变化估计，可能漏掉渐变或快速剪切。转录文件使用纯文本。把下面条目放进本地配置的 references 数组，才会在生产时影响研究与写作。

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
- voices 是有序候选，支持 piper、sapi、espeak、custom。Piper 需 piper 可执行文件和 JULY_PIPER_MODEL 指向已获许可的 ONNX 文件。sapi 需要 Windows 简体中文语音，espeak 需要 espeak-ng 及 cmn。custom 使用下节声音工作流。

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
