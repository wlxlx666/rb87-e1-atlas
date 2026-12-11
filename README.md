# Rb-87 能级与 E1 跃迁图

网站：https://wlxlx666.github.io/rb87-e1-atlas/

公开交互图，包含 n ≤ 8 的 52 个精细结构能级、287 对 E1 跃迁。可选择显示波长、约化跃迁偶极矩（ea₀ 或 D₂ 单位）、自发辐射速率，以及对应组合。页面保留数据来源、定义和估算限制。

支持手机与电脑访问、波长筛选、CSV/SVG 导出，以及带网站名称的 PNG/SVG 二维码。用“复制当前视图链接”可在其他设备恢复筛选与显示设置；不提供打开中的设备之间实时同步。

## 更新网站

编辑 `src/data.json`、`src/atlas.js` 或 `src/atlas_template.html`，执行：

```sh
python3 build.py
```

将源文件和生成的 `index.html`、`assets/` 提交到 `main` 分支。GitHub Pages 从仓库根目录发布，`.nojekyll` 用于直接发布静态文件。网站运行无需外部脚本、数据库或登录。

二维码由 `generate_website_qr.py` 生成，仅重新生成二维码时需要 qrcode、Pillow 和 Noto Sans CJK 字体；通常构建无需安装依赖。更换域名时更新该脚本的 URL 并重新生成二维码。

GitHub Pages 在中国大陆的可访问性需要按实际网络测试。
