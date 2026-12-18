# Blender Hair Cards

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

