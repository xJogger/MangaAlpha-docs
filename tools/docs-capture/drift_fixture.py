"""Tiny source and documentation fixtures for check_drift --self-test."""

FILES = {
    "source/internal/database/store.go": """
func (s *Store) ensureDefaults() {
    defaults := map[string]string{
        "api_rate_per_second": "1",
        "downurl_ttl_seconds": "1200",
        "range_block_size": "1048576",
        "range_cache_max_bytes": "10737418240",
        "page_cache_max_bytes": "5368709120",
        "max_page_size": "104857600",
        "page_prefetch_count": "4",
    }
}
""",
    "source/internal/database/low_bandwidth.go": """
const LowBandwidthPolicyKey = "low_bandwidth_policy"
func NormalizeLowBandwidthPolicy(policy string) string {
    switch policy {
    case "default_on", "force_on": return policy
    default: return "off"
    }
}
""",
    "source/internal/kobo/service.go": """
const SettingAutoPreconvertEnabled = "kobo_auto_preconvert_enabled"
""",
    "source/internal/httpserver/kobo_admin.go": """
var koboSettingDefaults = map[string]string{
    "kobo_convert_qps": "1",
    "kobo_base_url": "",
    kobo.SettingAutoPreconvertEnabled: "true",
}
""",
    "source/internal/httpserver/low_bandwidth.go": """
const (
    lowBandwidthWidth = 1280
    lowBandwidthCacheAge = 5 * time.Minute
    maxResamplePixels = 40_000_000
)
var workers = make(chan struct{}, max(2, min(4, runtime.NumCPU())))
func encode() { jpeg.Encode(&out, img, &jpeg.Options{Quality: 75}) }
""",
    "source/cmd/server/main.go": """
host := flag.String("host", envOr("FK115_HOST", "0.0.0.0"), "listen host")
port := flag.Int("port", envInt("FK115_PORT", 25600), "listen port")
data := flag.String("data-dir", "", "data directory")
open := flag.Bool("open-browser",
    envBool("FK115_OPEN_BROWSER", runtime.GOOS == "windows"), "browser",)
tray := flag.Bool("no-tray", envBool("FK115_NO_TRAY", false), "headless")
proxies := flag.String("trusted-proxies", envOr("FK115_TRUSTED_PROXIES", ""), "trusted proxies")
version := flag.Bool("version", false, "print version")
wait := flag.Int("wait-pid", 0, "internal: wait for previous process")
// flag.Int("commented-out", 0, "example only")
admin := os.Getenv("FK115_ADMIN_USERNAME")
""",
    "source/cmd/server/datadir.go": """
dir = deps.getenv("FK115_DATA_DIR")
if dir == "" {
    dir = "./data"
    if goos == "windows" { dir = resolveWindowsDataDir(deps) }
}
func portableDataDir() { return filepath.Join(filepath.Dir(exe), "data") }
""",
    "source/internal/httpserver/security.go": """
var defaultTrustedProxyCIDRs = []string{"127.0.0.0/8"}
""",
    "source/internal/updater/updater.go": 'func isContainer() bool { return os.Getenv("FK115_IN_DOCKER") == "1" }\n',
    "source/Dockerfile": "ENV FK115_DATA_DIR=/data\n",
    "docs/manual/admin/settings.md": """
| 参数键名 | 运行时默认值 | 单位 | 说明 |
| --- | --- | --- | --- |
| `api_rate_per_second` | `1` | req/s | API |
| `downurl_ttl_seconds` | `1200` | 秒 | URL |
| `range_block_size` | `1048576` | 字节 | Range |
| `range_cache_max_bytes` | `10737418240` | 字节 | Range |
| `page_cache_max_bytes` | `5368709120` | 字节 | Page |
| `max_page_size` | `104857600` | 字节 | Page |
| `kobo_convert_qps` | `1` | QPS | Kobo |
| `kobo_base_url` | `""` | URL | Kobo |
| `kobo_auto_preconvert_enabled` | `true` | 布尔 | Kobo |
| `low_bandwidth_policy` | `"off"` | `off` \\| `default_on` \\| `force_on` | Policy |

| 策略 | 用户端 | 服务端 |
| --- | --- | --- |
| `default_on` | 自动 | `1280px`、`40,000,000`、`75%`、`5 分钟`、`2~4` |
""",
    "docs/reference/cli-and-env.md": r"""
| 参数 | 环境变量 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `--host` | `FK115_HOST` | `0.0.0.0` | HTTP |
| `--port` | `FK115_PORT` | `25600` | HTTP |
| `--data-dir` | `FK115_DATA_DIR` | Windows：`<exeDir>\data`<br>Linux：`./data`<br>Docker：`/data` | Data |
| `--open-browser` | `FK115_OPEN_BROWSER` | Windows：`true`<br>其他平台：`false` | Desktop |
| `--no-tray` | `FK115_NO_TRAY` | `false` | Tray |
| `--trusted-proxies` | `FK115_TRUSTED_PROXIES` | 信任回环 | Proxy |
| `--version` | — | — | Version |

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `FK115_ADMIN_USERNAME` | — | Setup |
| `FK115_IN_DOCKER` | — | Container |
| `TZ` | — | Time |

### 可信反向代理默认范围

- 本机回环：`127.0.0.0/8`
""",
    "docs/en/manual/admin/settings.md": """
| Parameter Key | Runtime Default | Unit | Description |
| --- | --- | --- | --- |
| `api_rate_per_second` | `1` | req/s | API |
| `downurl_ttl_seconds` | `1200` | seconds | URL |
| `range_block_size` | `1048576` | bytes | Range |
| `range_cache_max_bytes` | `10737418240` | bytes | Range |
| `page_cache_max_bytes` | `5368709120` | bytes | Page |
| `max_page_size` | `104857600` | bytes | Page |
| `kobo_convert_qps` | `1` | QPS | Kobo |
| `kobo_base_url` | `""` | URL | Kobo |
| `kobo_auto_preconvert_enabled` | `true` | boolean | Kobo |
| `low_bandwidth_policy` | `"off"` | `off` \\| `default_on` \\| `force_on` | Policy |

| Policy | Client | Server |
| --- | --- | --- |
| `default_on` | Auto | `1280px`, `40,000,000`, `75%`, `5 minutes`, `2~4` |
""",
    "docs/en/reference/cli-and-env.md": r"""
| CLI Flag | Environment Variable | Default | Description |
| --- | --- | --- | --- |
| `--host` | `FK115_HOST` | `0.0.0.0` | HTTP |
| `--port` | `FK115_PORT` | `25600` | HTTP |
| `--data-dir` | `FK115_DATA_DIR` | Windows: `<exeDir>\data`<br>Linux: `./data`<br>Docker: `/data` | Data |
| `--open-browser` | `FK115_OPEN_BROWSER` | Windows: `true`<br>Other platforms: `false` | Desktop |
| `--no-tray` | `FK115_NO_TRAY` | `false` | Tray |
| `--trusted-proxies` | `FK115_TRUSTED_PROXIES` | Trusts loopback | Proxy |
| `--version` | — | — | Version |

| Environment Variable | Default | Description |
| --- | --- | --- |
| `FK115_ADMIN_USERNAME` | — | Setup |
| `FK115_IN_DOCKER` | — | Container |
| `TZ` | — | Time |

### Default Trusted Reverse-Proxy Ranges

- Loopback: `127.0.0.0/8`
""",
}


def write_fixture(root):
    for relative, content in FILES.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content.strip() + "\n", encoding="utf-8")
    return root / "source", root / "docs"
