# 海荔留学 · 公众号图文工作台

零依赖、类秀米的本地/云端公众号图文工作台，基于原有 29 篇秀米实测排版参数（`16px` / `line-height: 2` / `letter-spacing: 0.5px` / `padding: 0 2px` / 空 `<p>` `32px` 分段 / 原版片头 GIF 与 `01–05` 章节号 / 单行 10 张 Offer 轮播）。

## 在线访问
- GitHub Pages：`https://616699170yg-lgtm.github.io/haili-wechat-studio/`

## 通过代码更新新文章（一行命令）
1. 在 `articles/` 下新增或修改 `YYYY-MM-DD-slug.json`
2. 执行：
   ```bash
   bash publish.sh "新增：文章标题简称"
   ```
脚本会自动重建 `index.html`、`海荔公众号图文工作台.html` 以及 `outputs/<slug>/`，提交并推送到 `main`，GitHub Pages 约 30–60 秒自动更新。

> 说明：网页已加 `noindex, nofollow`，但 GitHub 免费版 Pages 仓库为公开状态；所有图片均已托管在 `img.xiumi.us`，不存放任何账号密码或 API 密钥。

## 中文写作与审校

项目内技能：[`$haili-chinese-writing`](.agents/skills/haili-chinese-writing/SKILL.md)。用于中文公众号写稿、改稿、查证和移动端排版。先核事实与适用条件，再写导语和章节；结构检查不会代替事实核验。

```sh
python3 -B .agents/skills/haili-chinese-writing/scripts/check_articles.py articles
```
