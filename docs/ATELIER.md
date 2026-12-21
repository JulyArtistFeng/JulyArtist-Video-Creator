# 广告导演室｜0.7.0 实验版

先选交付物。初次安装需要 Python 3.11 或以上、带 ffprobe 的完整 FFmpeg，放在 PATH。Windows 图形入口需要带 Tk 的 Python。所有输入都应有相应用途的授权，工作本会复制照片并嵌入参考片截图，请保存在私人目录。没有自动发布步骤。

|想做什么|从哪里开始|能得到什么|
|---|---|---|
|用商品、真人、二维或三维角色照片构思|双击 start-atelier.cmd，选择风格和照片创作|可浏览的导演工作本和 JSON，含机位、动作建议、声音方向、候选文案|
|查清原片哪些镜头要换人|选参考片换角，逐人给图，再选视频|逐帧寻找切点，每段展示一张代表帧。需逐段检查短插镜、倒影、背影、手和乘员|
|直接制作纸杯广告|选纸杯试拍，输入一张不含背景和盖子的正面印刷图|11 秒 16:9 三维试片，含配乐和可选配音|
|按照片实际生成新镜头或替换角色|使用下面的模型命令|需自备已验证的离线工作流。换角还需每位角色的逐帧遮罩，未实现自动全员换角|

## 先用小图试构图

在项目根目录运行。每次给一个新的输出目录，避免覆盖旧稿。Windows 启动器已安装时用 .venv 下的 Python。输入照片按文件顺序标号，最多八张。提供正脸、侧面和材质细节图时，在拍摄意图中说明它们是同一人。说明不可改变的字样、动作和接触点。

```sh
python -m pip install .
python -m july.atelier studio/first local/front.png local/side.png --subject "同一只灰狐，左耳有缺口，在空站台等最后一班车" --style drama
python -m july.atelier studio/check local/fox.png --subject "图一对应驾驶员，保留原车" --style drive --ref local/road.mp4 --recast
python -m july.porcelain local/print.png studio/cup.mp4 --height 1080 --voice local/end.wav
```

打开输出的 index.html，核对 board.json 和可选的 reference.json。参考片最长分析 180 秒，换角需恒定帧率 MP4，最多 12000 帧。原声需要 MP4 支持的音频编码。横版为主。换角用全帧变化寻找剪辑点，照片创作用参考段长中位数调整节拍。屏幕闪光、快速移动和遮挡仍可能误报。细节中心是图像梯度的重心，不能识别人物。

|风格|编排原则|声音|
|---|---|---|
|drive|空域、追踪、部件、反打、全景|让机械声先承担叙述，默认无旁白|
|scent|一股风贯通材质、人物和环境|短句和环境声错开|
|sport|低角和顶拍切换，动作跨场景|脚步和击打定拍|
|portal|建立困境，触发异常，在新空间兑现|撞击留白，最后点题|
|myth|形状匹配，尺度和色温翻转|长音垫底，转折再说话|
|drama|视线反打、前景遮挡、双层调焦|对白前让脚步停下|

纸杯试拍需可生成动态库的 GCC 或 Clang，Linux 默认 cc，Windows 可将环境变量 CC 设为 MinGW 的 gcc 路径。建议使用印刷原稿，竖直居中，左右留白，正面填满图片，不含透视背景。固定近似杯型和五段相机路径，不能重建任意包装。使用参数曲面、透视射线、水面反射、移动灯光和前景虚化。输入图片用于杯身贴图，杯盖和背面是近似设计。可选尾句最长 3.35 秒。该分支不依赖生成模型。

## 配置本机模型

默认关闭。确认模型、节点、缓存和工作流可信且离线后再启用 JULY_TRUST_LOCAL=1。自定义节点会执行代码，节点名筛查无法保证断网，请在断网环境运行。图片会暂存于指定的本机输入目录，本机服务也可能保留历史和输出。禁止把密钥放在配置或提示词里。

1. 可选视觉编导。给 --vision 传已安装的本机 Ollama 多模态模型名，图形入口可设 JULY_ATELIER_VISION。服务仅用 127.0.0.1:11434。模型需支持图片和 JSON。逐图提取身份，补写动作、声音、接点和尾句。无模型时只做色彩、尺寸、细节分布和规则分镜。身份说明无法保证输出像本人。
2. 视频生成。将自有 ComfyUI API 格式节点图放入 JSON 的 graph 字段，填入 input_node 文本节点号、field 文本字段名、output_node 输出节点号。可选 seconds_node 和 seconds_field 传秒数。slots 对应每个读取节点的字符串文件字段，例如单图 {"image0":["12","image"]}，多图递增。换角使用 {"actor":["12","image"],"source":["17","video"],"mask":["18","video"]}。节点编号依实际图修改。必须接通到输出，视频输出用恒定帧率 MP4。--inputs 指向服务实际 input 目录。服务只访问 127.0.0.1:8188。本项目未附模型权重和通用节点图。
3. 换角时按图像顺序重复 --mask。每图代表一位演员，黑色保护、白色替换，尺寸、帧率和总帧数与原片一致。模型需支持整段视频和动态遮罩，先以小段验证显存。遮罩不要互相覆盖。逐人串行合成，压缩会有微小像素变化。发生无变化、满屏遮罩、时长偏差或保护区整体异常时会停止。小面积变化可能被抽样漏掉。遮罩之外的漏人仍需人工判断。
4. 照片生成先输出 silent-review.mp4。可给 --music 提供足长授权配乐和 --voice 提供一句录音，或按照 [配音部署](ROOM.md) 配置本机语音模型后传 --speaker 选择音色。尾句自动压低背景。带声输出 review.mp4。换角直接保留原声。
5. 照片生成可启用 --cache。镜头指令、视觉模型名、照片和工作流文件相同且文件摘要有效时复用合格镜头。需要重拍时删除对应缓存，替换权重后应换缓存目录。启用视觉模型时每镜抽三帧检查身份和接触，失败需修改后重跑。它不验证配音自然度，也无法证明整段动作合理。

```sh
python -m july.atelier studio/ad01 local/product.png --style scent --subject "磨砂瓶，窗边第一束光" --graph local/photo.json --inputs local/ComfyUI/input --music local/music.wav --voice local/end.wav --cache studio/reuse
python -m july.atelier studio/cast01 local/fox.png --style drive --subject "驾驶员换成图一" --recast --ref local/car.mp4 --mask local/driver.mp4 --graph local/replace.json --inputs local/ComfyUI/input
```

## 验收边界

运行 python -m unittest tests.test_atelier -v。测试覆盖高速插镜、照片隐私与转义、身份合同、绑定、缓存损坏、三维视角、遮罩与真实编码混音。测试中的模型响应是替身，未证明任意真人、二次元或多角色生成质量。独立素材实验已完成纸杯试片和三段机械眼插镜，尚未通过全片角色替换、自动分割、真实本地视频模型联调、商业审美盲测和发布许可审核。发布前检查标识、人物授权、原片及声音权利、平台要求。
