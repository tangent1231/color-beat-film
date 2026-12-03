# color-beat-film · 色彩卡点视频生成器

照片黑白打底，跟着音乐鼓点把一块块真实颜色区域"弹"出来，最后全彩漫入——
即抖音/B 站上流行的"色彩卡点 / 一秒点亮彩色"效果。全自动：给照片和音乐，输出成片。

## 效果流程

每张照片：闪白切入（纯黑白）→ 每半拍弹出一个颜色类别（整片同色一起亮，例如所有天空、所有黄墙）
→ 第 5 拍全彩漫入 → 闪白切下一张 → 结尾全彩蒙太奇 + 渐黑。
画面完全静止，无推拉缩放；弹出动画做预触发，色块在鼓点落下的瞬间刚好完全亮起。

## 文件

| 文件 | 作用 |
| --- | --- |
| `seg.py` | HSV 颜色分割：每张照片按颜色类别（天空/薄荷绿/树叶/黄/橙红/木色…）生成互斥 mask，同色不连通区域合并为一整块 |
| `analyze_music.py` | 音乐节拍分析：FFT 频谱通量 + 自相关估 BPM、分段能量 |
| `fit_beats.py` | 把节拍网格对齐到鼓点相位（comb 拟合） |
| `render.py` | 渲染主程序：黑白底 + 鼓点预触发的颜色弹出 + 全彩漫入 + 闪白切镜，pipe 给 ffmpeg 合成 |
| `plan.json` | 每张照片的弹出顺序（哪个鼓点弹哪个颜色类别） |
| `seg/` | 分割产物（mask 数据 + info.json + 预览图） |
| `校园色彩卡点_CedarShed版.mp4` | 示例成片（Koloto《Cedar Shed》27s 鼓点段，140 BPM，9 张照片 28s） |

## 依赖

macOS / Linux：`ffmpeg`、Python 3.9+、`numpy`、`Pillow`

## 用你自己的照片和音乐

1. 照片命名 `IMG_XXXX.JPG`，修改 `seg.py` / `render.py` 里的路径和 `IDS` / `ORDER` 列表
2. 跑 `python3 seg.py` 生成 mask（看 `seg/sheet_*.jpg` 预览，调 `CLASSES` 里的 HSV 阈值）
3. 跑 `python3 analyze_music.py 你的音乐 onset.npy` 和 `fit_beats.py onset.npy out.png` 得到 BPM 和相位
4. 改 `render.py` 顶部参数：`MUSIC`（音乐路径）、`MUSIC_START`（截取起点，对齐鼓点）、`BPM`
5. 重新生成 `plan.json`（脚本见仓库 README 讨论或按 seg/info.json 手写），跑 `python3 render.py`

## 关键参数（render.py）

- `POP_BEATS`：每张照片在哪些拍弹出（默认每半拍一次：1.0–4.5）
- `POP = 0.12`：弹出动画时长；预触发 0.09s 让色块正好在鼓点上亮满
- `FLOOD`：全彩漫入时长；`FLASH`：切镜闪白时长
- 输出 1920×1440 30fps H.264 + AAC

## 版权提示

示例音乐 Koloto《Cedar Shed》仅作学习用途，公开发布请自行替换有授权的音乐。
