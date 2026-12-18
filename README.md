# Blender Hair Cards

用参考图规划发流，在 Blender 中生成可编辑的贝塞尔曲线和发片。每束头发都保留控制曲线，可以单独调整发根、弧度、扭转和发梢。已在 Blender 5.1.2 测试。

## 适用范围

- **发型搭建**：从刘海、鬓发、马尾和长卷发开始。双环髻、编发和盘发需要分组描线，手工确定交叉处的前后关系。
- **模型修复**：适合重建 AI 生成角色上黏成块的头发。旧头发与脸共用网格时，请在副本中先隔离面部和头发，确认替换效果再隐藏旧发。
- **游戏角色与近景展示**：U 控制发片横向弧度，V 控制沿发长的弯曲精度。近景可以加密，游戏版需要另外检查面数、透明排序和材质。

脚本读取 JSON 标点。使用 Codex 时由视觉模型根据图片规划标点，也可以自行填写。单张图看不到的背面需要推断。工具不自动完成碰撞求解、骨骼绑定、物理模拟或 UE 导入。

## 如何使用

1. 下载并解压仓库，将文件夹改名为 `blender-hair-cards`，确保 SKILL.md 直接位于该目录下。安装位置和调用示例见下文。
2. 准备正面与侧面参考图，复杂盘发再补背面图。提供目标头模副本或实际头宽，标出希望保留的分缝、发际线和扎点。
3. 在 Codex 中上传图片并调用技能，或在仓库根目录运行下方命令直接尝试三套样例。命令中的 blender 需可执行，输出文件名必须是新名称。
4. 打开输出文件，选中 Guide 曲线并按 Tab 进入编辑模式。G 移动控制点，Alt+S 调整半径，Ctrl+T 调整扭转。切到材质预览或 Cycles，检查发丝遮罩、额角和后颈。

Build editable Bézier-driven hair cards from annotated guides in Blender. Includes a Chinese Codex skill, a standalone Blender script, and three example hairstyles. Tested with Blender 5.1.2.

## Quick start

From the repository root, run the following with Blender on your PATH. Choose a new output filename on each run.

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/cards.py -- references/waves.json waves.blend
```

Open the result in Blender, select a Guide curve and enter Edit Mode. Move points to reshape the hair. Use Material Preview or Cycles to see strand masks. The script runs locally without an external API. It reads JSON guides, not raw photographs.

## 中文使用说明

将整个仓库目录命名为 `blender-hair-cards`，放入 `~/.codex/skills/`。新开会话，上传参考图并说明目标头模、头宽和用途。例如：

> 使用 $blender-hair-cards 根据正面和侧面参考图制作可编辑发片，保留原头模，另存为新文件。

由视觉模型或使用者把参考图转换为标点。单图无法确定背面深度。也可以直接用上面的命令运行示例，无需 Codex。

| 样例 | 内容 |
| --- | --- |
| [fringe.json](references/fringe.json) | 正面像素标点、刘海和鬓发 |
| [pony.json](references/pony.json) | 马尾扎点后的内外层 |
| [waves.json](references/waves.json) | 三维导线与长卷发 |

详见[标点及双轴细分](references/guide.md)和[工作流程](SKILL.md)。高细分和独立细丝会增加三角面数。游戏导出前需检查预算、穿插、材质和绑定。仓库不包含人物模型或游戏工程。

[MIT License](LICENSE)

