# 文档截图与参数漂移检查

使用包含内置网页阅读器的 MangaAlpha 发布二进制。流水线启动一个仅监听回环地址的临时实例，用真实 API 初始化账号、扫描两座实体书库并创建联合书库。样书封面与画页由 Pillow 原创绘制，截图与数据库均使用独立的演示数据。

## Linux 环境

- 系统 `python3` 需要 3.9 或以上版本，以及 Pillow 9.4 或以上，并启用 WebP 支持。可以用 `python3 -c 'from PIL import features; assert features.check("webp")'` 验证。
- 浏览器 Python 需要 Playwright 和其配套的 Chromium。在独立虚拟环境装好 Playwright 后运行 `playwright-python -m playwright install chromium`。Chromium 还需要发行版提供的运行库。
- `run.py` 从 PATH 查找 `playwright-python`，找不到时使用启动它的解释器。`--playwright-python` 和 `--system-python` 可分别覆盖这两个解释器。浏览器解释器只需要 Playwright，系统解释器负责素材生成及编码。
- 封面字体优先在用户字体目录和系统字体目录中查找 CJK 字体。可通过 `--font` 指定同一份字库以复现封面字形。没有 CJK 字体时，封面使用拉丁标题。网页内的中文由 Chromium 和已安装的字体渲染。

## 生成截图

```sh
python3 tools/docs-capture/run.py --binary mangaalpha --tier core

python3 tools/docs-capture/run.py --binary /path/to/mangaalpha --tier full \
  --only web-home,web-oneshot-edit,eink-home-phone --keep-temp

python3 tools/docs-capture/run.py --tier core --only android-reader-bars \
  --android-roborazzi-dir /path/to/roborazzi
```

`core` 选择 38 个网页场景和 4 个 Android 场景，共 79 张图。`full` 含全部 core 场景，并增加 27 个网页场景，共 131 张图。网页输出为 2x 像素密度。标准网页有浅色与深色两版，电纸书场景为单色。Android PNG 来自 MangaAlpha 的 `ReaderUiScreenshotTest`，按原始文件名递归匹配，使用 Lanczos 将 mdpi 图像放大至 2x。缺少的 Android PNG 会跳过。

默认把 WebP 写入 `docs/public/shots/`，并合并 `docs/.vitepress/shots-manifest.json`。清单尺寸以 CSS 像素计。使用 `--only` 增量刷新时，同一清单中的其他场景会保留。使用 `--out-dir` 和 `--manifest` 可以把一轮输出写到独立位置。用 `--keep-temp` 检查合成样书、原始 PNG、坐标清单和服务器日志。用 `--headed` 调试交互，或用 `--timeout` 调整主要等待时限，单位为秒。

三个阶段也可以分开调用。

```sh
python3 tools/docs-capture/generate_demo.py --out-dir ./capture-work/demo
playwright-python tools/docs-capture/capture_web.py --binary mangaalpha \
  --demo-dir ./capture-work/demo --out-dir ./capture-work/raw --tier core
python3 tools/docs-capture/postprocess.py --raw-dir ./capture-work/raw --tier core
```

`shots.json` 是场景目录。新增场景时填写唯一 ID、层级、主题、视口、路由、目标文档和中文替代文本及说明。网页路由中的 `{series_main}`、`{book_main}` 等占位符由扫描后的 ID 替换。`ready` 选择器验证目标内容已呈现。交互步骤按顺序运行，支持 `click`、`wait`、`fill`、`scrollTo`、`eval` 与 `dismissToasts`。失败的交互和缺失的标注目标会输出警告。若目标页面无法加载，进程继续处理其他场景，最终退出非零并保留已有网站产物。

`click` 和 `fill` 接收 `selector`，`fill` 还需要 `value`。`wait` 可用 `selector` 和可选的 `state`，也可用返回真值的 JavaScript `expression`。`scrollTo` 接收 `selector` 和可选的 `block`，或一对页面坐标 `x`、`y`。`eval` 执行受信任目录中的 JavaScript 表达式。带等待的步骤可用 `timeoutMs` 覆盖默认 3500 毫秒。`callouts` 使用目标选择器和数字标签，捕获时记录视口坐标，编码时统一绘制。

发布文档可以用 `<ThemedShot id="web-home" />` 读取清单。显式组件属性可以覆盖同名字段。使用同一版本的二进制、Chromium、Pillow 和字体可保持渲染一致。截图统一显示演示时间、索引耗时与路径，应用生成的会话标识和 Kobo 同步密钥预览以占位符显示。后台截图隐藏实时更新提示横幅。

## 发行前检查

将对应发行版本的 MangaAlpha 源码检出到本地并运行以下命令。

```sh
python3 tools/docs-capture/check_drift.py --source-repo /path/to/MangaAlpha
python3 tools/docs-capture/check_drift.py --self-test
python3 -m unittest discover -s tools/docs-capture -p 'test_*.py' -v
npm run check && npm run docs:build
```

漂移检查读取系统设置默认值、Kobo 配额、低带宽策略、CLI 参数与环境变量表，以及平台数据目录和可信代理默认范围。报告包含文档与源代码的差异，发现漂移或无法读取源值时退出非零。如果上游重构了默认值的声明位置或语法，更新提取规则与测试夹具后重新运行检查。
