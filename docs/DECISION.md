# 《借光》九镜抉择版

故事只有一个问题。一个只剩一格电的机器人，会不会救一朵快要枯萎的花？

在第四镜，手先收回胸前，视线向下，眼睛短暂合上。它重新看向花，才把光递出去。这一秒沿用同一套三维模型、材质和场景，改变头部转角、护住电芯的动作、目光和摄影机位置。全片 16.5 秒，无对白。配乐在决定前压低，光点来回时声像跟随运动。

## 观看与复现

在 [Last Light screening](https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/actions/workflows/film.yml) 下载成功运行的 JulyArtist-Last-Light。先看 master.mp4，再看 takes.jpg。试拍图从上到下依次为 guarded、measured、close。每行从左到右为第 102、109、112、124 帧。失败运行同样保留排查材料，先查看 qa.json 的 technical_pass 和 issues。

Linux 或 WSL 需要 Python 3.11+、C 编译器和 FFmpeg。在项目根目录执行下列命令，输出目录必须尚未创建。

```sh
python -m pip install '.[film]'
cc -std=c11 -shared -fPIC -O3 -ffast-math july/lens.c -lm -o lens.so
python -m unittest tests.test_decision -v
python -m july.short --lib ./lens.so --output decision --choice
python -m july.short --lib ./lens.so --output previous --insert
```

## 如何判读

- takes.json 记录候选的双眼面积比例、画面边距和垂直位移。按 180 × 320 归一化，最低边距 6 像素，垂直位移至少 12 像素，较小眼睛的面积至少达到另一只的 32%。不合格的候选不参与选择。无可用候选时停止制作。
- qa.json 记录从编码文件重新读取的眼部位置、眨眼、停顿前后双声道电平、花苞姿态和亮灭顺序。若复核不合格则标记 rejected。通过后进入人工审片。
- 对照时保持相同播放音量，先看 3.5–6.8 秒，再完整看一遍。请观众复述角色做了什么、付出了什么代价、最后的光从哪里来。不要提前解释剧情。

这些阈值针对这一个角色、机位和青色发光眼睛。镜头候选均由项目编排。算法可以排除一些构图问题，表演感染力、听感、故事理解和留存仍需独立观众验证。
