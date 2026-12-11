# Rb-87 能级与 E1 跃迁图

网站：https://wlxlx666.github.io/rb87-e1-atlas/

公开交互图，包含 n ≤ 10 的 88 个精细结构能级、681 对 E1 跃迁。可选择显示波长、约化跃迁偶极矩（ea₀ 或 D₂ 单位）、自发辐射速率，以及对应组合。页面保留数据来源、定义和估算限制。

支持手机与电脑访问、波长筛选、CSV/SVG 导出，以及带网站名称的 PNG/SVG 二维码。用“复制当前视图链接”可在其他设备恢复筛选与显示设置；不提供打开中的设备之间实时同步。

## 更新网站

编辑 `src/data.json`、`src/atlas.js` 或 `src/atlas_template.html`，执行：

```sh
python3 build.py
```

将源文件和生成的 `index.html`、`assets/` 提交到 `main` 分支。GitHub Pages 从仓库根目录发布，`.nojekyll` 用于直接发布静态文件。网站运行无需外部脚本、数据库或登录。

二维码由 `generate_website_qr.py` 生成，仅重新生成二维码时需要 qrcode、Pillow 和 Noto Sans CJK 字体；通常构建无需安装依赖。更换域名时更新该脚本的 URL 并重新生成二维码。

GitHub Pages 在中国大陆的可访问性需要按实际网络测试。

## n ≤ 10 数据生成

`tools/extend_to_n10.py` 使用固定 ARC 3.8.0 环境补充 n=9、10，并保留 GitHub 修改后的全部 n≤8 原始记录。新增 36 个能级、394 对跃迁，包含 L/M 系列；其中 10 个能级为 ARC 收录的 NIST 能量，26 个为模型估算。新增偶极矩全部为模型值。G 态模型没有解析 J 分裂，不代表测得了简并能级。

辐射速率字段继续采用 `gamma_over_2pi_Hz`，页面按 γ = 2π × ν 显示，不恢复旧的 Einstein A 数据列。复算脚本仅应在专用虚拟环境运行：安装 `ARC-Alkali-Rydberg-Calculator==3.8.0` 后运行 `python tools/extend_to_n10.py`，再运行 `python build.py`。脚本将 ARC 缓存放在仓库上级的 `.arc-data`；数值接口和物理参数未改动。校验记录见 `data/n10-validation.json`。网页构建仍无需 ARC。
