# 部署与日常操作

## 单机安装

使用 Python 3.11 或更高版本，自动检查使用 Python 3.12。先进入克隆的仓库。项目代码留在仓库，现场配置放在已忽略的 local/，输出和数据库放在 studio/。不要提交账号数据、参考片或凭证。

### Windows 快速启动

下载 main 的源码压缩包并完整解压，确认安装 Python 3.11+ 后双击仓库根目录 start-studio.cmd。首次创建 .venv 并通过 pip 安装项目，默认读取 examples/observatory.json。脚本优先使用已有的 local/channel.json，可复制示例到该位置后修改。访问地址为 http://127.0.0.1:8765 。若浏览器没有自动打开，复制命令窗口里的地址即可。安装失败可在该目录执行 `start-studio.cmd --check` 查看错误。操作系统语音不是此配乐模式的前提。

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe -m july doctor
.\.venv\Scripts\python.exe -m july run --topic spin
Start-Process .\studio\index.html
```

没有 py 时用已安装的 python.exe 绝对路径。默认查找微软雅黑粗体、Windows PowerShell 和简体中文 SAPI。若系统只有英语音色，安装可用中文语音或指定其他本地配音引擎。doctor 显示候选引擎，实际朗读以 run 为准。

### Ubuntu

```bash
sudo apt-get update
sudo apt-get install -y python3-venv ffmpeg fonts-noto-cjk espeak-ng
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
python -m july doctor
python -m july --config examples/offline.json run
```

其余示例使用已激活环境的 python。FFmpeg 需包含 libx264、AAC 和常用滤镜，查找次序为 JULY_FFMPEG、系统 PATH、imageio-ffmpeg。JULY_FONT 可指定中文字体绝对路径。环境变量由父进程传入，程序不自动读取 .env。启动配置示例见根目录 .env.example。

## 本地交互工作台

```bash
python -m july --config examples/observatory.json studio --open
python -m july --config local/channel.json studio --port 8766 --daily 09:00
```

二选一。第二条需要先准备私有配置。页面提供制片、逐镜口播、成片播放、来源、质检、核准导出、退回、登记作品与累计统计。待审状态不能直接登记作品号。工作台按最近 80 条展示，历史全量用 list 查询。MP4 支持拖动进度，技术审核包中的文件按摘要核对。只允许本机 IPv4 回环访问，写操作会校验来源和一次服务会话的随机值。不要用反向代理公开页面，不要从不可信设备共享本机账号。每个目录只运行一个调度服务。

`--daily` 按本机时区，在当天指定时间之后尝试一次，启动时已过指定时间会补当日任务，不补前几天。仅在进程运行期间调度。它和 tick 共用日期去重，点击「制作下一条」是额外的手动任务。定时功能没有安装系统服务或发起投稿。可先用独立目录 `--root studio/practice` 测试，避免影响正式栏目记忆。

## 从研究到交付

1. `python -m july --config examples/feedback.json research` 只取信号。把本地配置的 signals 改为自己的 JSON 路径。type 支持 demand、trend、competitor，来源 source 必填，weight 在 0 到 10 之间。请去除个人信息。
2. `python -m july --config local/channel.json run` 生产一条。默认离线使用策划库，重复执行跳过已选题。require_signals 打开后无有效信号或无匹配时停止。可选配置见 [模型与素材](MODELS.md)。
3. 查看 studio/index.html 和任务目录。review 表示等待人工确认。逐条核对原文、口播、画面、标题、署名、配音权利、音乐、AI 声明和账号方向。用实际任务号替换 JOB。退回用 `python -m july reject JOB`。
4. 完成核对后运行 `python -m july approve JOB --reviewed-rights-facts-aigc`。程序比对数据库中的 SHA-256 并创建 delivery/。ready 只表示本地文件已交付。任何文件改动需重新生成、重新审核。
5. 在[抖音创作者中心](https://creator.douyin.com/)或官方客户端自行选择账号、上传 master.mp4、设置 cover.png、复核 douyin.txt 和平台声明，确认后发布。视频已烧录字幕，避免叠加重复字幕。审核期间不得将作品当作已公开。
6. 确认真实作品后用 `python -m july receipt JOB ITEM_ID` 登记链接中的数字作品号。reported 仅代表人工登记。程序不会要求密码或令牌。
7. 将有权使用的作品统计映射为 [CSV 列头](../examples/metrics.csv)。每行填写作品号、观测 Unix 秒、累计播放、点赞、评论、分享、完播率小数 0 至 1 和来源。UTF-8，作品号保持文本，避免表格软件转换为科学计数法。不同平台后台原始表格需要先映射字段。执行 `python -m july metrics local/works.csv`，再执行 `python -m july memory`。同一作品与时间重复导入幂等，冲突数据整批回滚。

## 导入自有数据

支持直接录入、统一 CSV 和自定义列名。网页完播率填 0 至 100 的百分数。统一 CSV 填 0 至 1 的比例。导出表标题和单位随后台及版本变化，先打开表头，按 [列名示例](../examples/columns-cn.json) 将自己的七列对应起来。列名示例用于本地映射，没有假设抖音一定导出这些列。

```bash
python -m july metrics local/works.csv --mapping local/columns.json
python -m july memory
```

- 映射的 scope 固定为 cumulative，仅适合累计数据。unit 为 percent 时 52.4 和 52.4% 均为 52.4%，ratio 时需写 0.524。编码可设 utf-8-sig 或 gb18030。观测时间使用 Unix 秒或 ISO 8601 带时区的日期时间，如 `2026-12-10T09:00:00+08:00`。不要用作品发布时间替代观测时间。估算值、科学计数法、缺失数据和未登记作品须先处理。
- 计划导入时将同一 JSON 对象放在配置的 metrics_mapping 下，metrics_inbox 指向只保存本账号累计 CSV 的目录。先写临时文件，完整后再改扩展名为 .csv。每份文件独立提交，记录文件摘要。同一作品同一时刻相同统计不重复计入，冲突拒绝整个文件。仅对采集口径一致的作品比较，记录更正后要核对历史。
- 不需要创作者账号密码。不要把真实回执、素材许可、原始 CSV、浏览器 Cookie 或令牌上传到公开仓库。没有后台权限时保持字段为空并暂缓导入，不使用演示数据替代。

## 调度和恢复

- `python -m july --config local/channel.json queue` 将配置快照入队。`python -m july work` 领取最早的一条，完成后退出。建议每个工作目录一个工作进程。
- 使用系统任务计划程序或 cron 每天调用一次 `python -m july --config local/channel.json tick`。设置工作目录为仓库并使用虚拟环境解释器的绝对路径。按运行机器本地日期去重，请设置正确时区。不会自行安装后台服务。
- 配置 metrics_inbox 为 CSV 目录时，tick 先导入快照，再按日期检查生产槽位。错误文件会中止此次执行。已经产生的同日失败任务需修复后单独重试。重复点击 run 不使用日期去重。
- `python -m july list` 查看任务，`python -m july history JOB` 读取数据库审计。失败或退回后用 `python -m july retry JOB` 创建关联的新任务，默认沿用原配置并重新选题。指定 --config 可更换配置。确认旧进程确已停止才可使用 `python -m july retry JOB --recover-interrupted`。恢复为整条重跑。
- `python -m july dashboard` 重建本地只读审片页。指定全局参数 --root 或环境变量 JULY_HOME 可隔离数据。备份前停止生产，复制整个 studio 目录及私有配置。不要把数据库放在公开目录或通过网络共享。
- 更新程序前备份。拉取更新后重新执行安装命令。当前预览版无跨版本自动迁移，回退时同时恢复原版本代码与对应数据备份。

## 常见故障

| 现象 | 排查 |
| --- | --- |
| 没有可用新选题 | 月球题库三条，行星模式四条。复测可加 --repeat，持续运营请提供新选题或打开动态发现 |
| voice 失败 | 查看 history 的 fallback，核对可执行路径、中文音色及声音模型许可 |
| 来源与引文不匹配 | 查原文是否变化、是否动态加载或跳转。更新证据后重试，保留旧任务 |
| rejected | 查 review-*.json 的具体镜头和错误，替换素材或重做音轨，不能强制放行 |
| 找不到模型 | 检查本地服务、信任开关、模型是否已安装、工作流输入输出编号和生成时长 |
| 文件哈希变化 | 保留原目录用于追踪，重新制作并审核新版本 |

## 审片与选声

启动后可利用本机已有视频做[逐镜审片和配音盲听](ROOM.md)。音色模型需要另行配置，基本视频分析不需要模型。
