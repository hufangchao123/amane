<div align="center">

<img src="assets/logo.svg" width="96" alt="Amane logo">

# Amane（运维增强版）

**上游 [sqzw-x/amane](https://github.com/sqzw-x/amane) 的分支：在元数据服务之上，补一套媒体库日常运维能力**

[![Upstream](https://img.shields.io/badge/上游-sqzw--x%2Famane-3385ff)](https://github.com/sqzw-x/amane)
[![Base](https://img.shields.io/badge/基线-v0.32.0-lightgrey)](https://github.com/sqzw-x/amane/releases)
[![License](https://img.shields.io/badge/License-GPL--3.0-blue.svg)](LICENSE)

[**快速开始（compose）**](docs/部署指南.md#快速开始compose五分钟) · [功能说明](#我们新增了什么) · [与上游的关系](#与上游的关系) · [部署形态](#部署形态)

</div>

---

## 这是什么

本仓库是 **Amane 的一个分支**，不是另起炉灶的新项目。

[Amane](https://github.com/sqzw-x/amane) 本身是一个影片**元数据服务**：以番号为单位管理影片条目，多源刮削、字段级择优，并可把 NFO 与图片写到视频旁，供 Emby / Jellyfin 识别。它擅长「元数据」，但不负责「媒体库日常运转」——文件从哪来、什么时候搬、重复了怎么办、字幕缺了谁去补、删错了怎么回滚。

Amane 在生产环境里跑起来之后，这些活通常要再挂一个独立面板来做。本分支做的事情就是：**把这些原本要靠外挂面板完成的运维动作，按上游的代码风格搬进 Amane 本体**，做到一个容器、一套配置、一份数据库、一个页面。

- 上游源码：`github.com/sqzw-x/amane`（GPL-3.0）
- 本分支基线：上游 `v0.32.0`（本地 tag `base-0.29.0`）
- 交付形态：在源码上构建的自建镜像 `amane-enhance:<上游版本>-enhance.<序号>`，上游代码结构、命名风格、命令入口一律保持不变

## 我们新增了什么

按「日常会遇到什么麻烦」组织，每一行都是本分支新增的能力。

| 功能 | 干什么用的 | 页面入口 |
|---|---|---|
| **字幕补全** | 按番号或按媒体库批量下载字幕，支持 subtitlecat / avsubtitles 等站点；缺字幕的番号单列清单（区分分卷、直链、站点没有、没试过四种原因），可逐条重试 | `/subtitles` |
| **本地转写生成字幕** | 站点没有字幕时，用 Whisper 从音轨转写出字幕（ffmpeg 抽轨 + 响度归一 + VAD），可选再翻译成中文；批次进度可见、可取消 | `/subtitles` |
| **一手字幕管理** | 查看、上传、下载、删除某个视频旁的字幕文件；语言标记、扩展名白名单按库配置 | `/subtitles` 的「字幕管理」标签页（按库列出全部视频与字幕）、媒体表格行尾的字幕图标、片库条目详情页的「视频文件」卡片 |
| **洗版（本地 + STRM）** | 同一番号有多份时按多维度排序留一份、其余搬进洗版回收站；维度可排序：画质档位 → 字幕优劣 → 码率/体积 → 容器 → 路径；可对某组「全部保留」或「忽略」，回收站到期自动真删 | `/wash` |
| **洗版自动执行判据** | 只有当两组差异足够明确（档位不同、或同档位体积差达到阈值且时长可比）才自动执行，避免把原盘换成预览片 | 设置 → 洗版 |
| **刮削完成后转移** | 刮削成功/失败分别转移到指定目录，三个目录都可选；附属文件（字幕、NFO、图片）跟着视频走，重名自动加序号，库内索引同步改路径 | 媒体库设置 |
| **NFO 修补** | 批量补全缺失的 `<thumb>`、去掉无效导演行；写入改为临时文件 + 原子替换，不会写出半截 XML | `/maintenance` |
| **演员头像校验** | 判定头像链接是「正常 / 坏链 / 未知」三态，只有确认为坏链的才清空，避免误删 | `/maintenance` |
| **媒体库刷新** | 整理、转移完成后自动触发 Emby 库刷新，也可以手动刷；多库任务按库分别刷新 | 媒体库页、任务页 |
| **通知** | webhook / Bark / ServerChan / Telegram 多通道，任务失败、洗版结果、周报都可推；周报内容分区可配，标题与正文有长度上限 | `/notifications` |
| **写操作留痕** | 记录谁在什么时候改了什么（含来源 IP、路径、结果），401/403 不落库、不记请求体，自动保留最近 5000 条 | `/audit` |
| **任务与例行扩展** | 新增数据库整理（VACUUM + WAL 检查点）、字幕巡检、洗版扫描/执行、媒体库刷新等任务类型与例行任务；任务列表显示结果摘要（如「取到 1 / 缺 2」）并可展开子任务 | `/tasks`、`/schedules` |
| **内置助理扩展** | 助理可以发起上述运维任务（19 种任务 + 9 类例行）、查库、查缺口；销毁类操作强制走审批；SQL 走只读沙箱并带表级黑名单 | `/agent` |
| **设置页环境变量编辑器** | 直接在页面编辑启动期环境变量（`.env`）：写入前按配置模型校验，部署级键只读，已被容器环境变量接管的键置灰，敏感值以 `***` 占位不落明文 | 设置 → 环境变量 |
| **稳定性与安全加固** | 磁盘读取改三态判定（存在/不存在/读不到），挂载抖动不再清空索引；文件监控加锁并展开整体移入的目录；转移与整理消除命名竞态；删除、清理、导出路径增加授权根与真实路径校验；插件按世代加载；配置与插件接口响应脱敏 | — |

### 刻意没做的几件事

- **115 中转**：网盘搬运交给专门的搬运工具做，本分支不重复实现。
- **应用内备份面板**：数据库备份放在宿主机定时任务里更可靠，也避免备份逻辑和写事务抢锁。
- **体检面板**：能读的指标已经分散在概览、任务、留痕页，不再单独做一个页面。

## 与上游的关系

- **不跟 `main`，只跟发版 tag**：上游 `main` 会被改写，tag 不会移动。
- **同步方式**：`git replace --graft` 嫁接共同祖先 + `git fetch --deepen` 取足历史，再合并；两侧迁移脚本同父时用 `alembic merge` 生成一个空合并点，合并后跑全量测试。
- **改动原则**：新增功能一律按上游分层（`handlers/` 放执行、`api/routes/` 放路由、`library/` 放库内逻辑、`db/repos/` 放存取），不引入新的框架依赖；前端沿用 Mantine + TanStack Router，文案保持中文。
- **数据库**：每次加表、加列、删枚举成员都配 alembic 迁移；删任务类型时按枚举**名字**清理历史行，避免旧数据让列表接口报 `LookupError`。

## 界面

截图取自一个空的演示实例（番号 `ABC-123`、`DEF-001` 是假数据），只用来看页面长什么样。

### 字幕（`/subtitles`）

一个入口两个标签页：**字幕补全**（从站点取、或本地转写）与 **字幕管理**（按库看每个视频旁边已经有哪些字幕文件，可上传/下载/删除）。分成两个侧栏项会让人以为要各点一次，所以合并成一个。

![字幕（`/subtitles`）· 字幕补全](docs/screenshots/subtitles.png)

「字幕补全」把来源状态与缺口数量分开看：左边是当前启用的站点，中间是还缺字幕的份数与原因；下面按「网络下载 / 本地转写」两张卡分开操作，站点都没有时才走 whisper 转写。缺口清单里每条都写清原因（分卷不适用、网盘直链没有本体、上轮下载报错、站点没收录、还没试过）与尝试次数，可以逐条重试。

![字幕（`/subtitles`）· 字幕管理](docs/screenshots/subtitle-manage.png)

「字幕管理」按库列出视频与其旁的字幕文件（文件名、语言、体积、修改时间），支持「全部 / 有字幕 / 缺字幕」筛选；行尾「管理」打开该视频的字幕对话框，上传、下载、删除都在里面。

### 洗版（`/wash`）

![洗版（`/wash`）](docs/screenshots/wash.png)

同番号多份文件按偏好挑一份留下：候选分组直接给出「保留 / 落选」与能释放多少空间，每一行都能手动改成「留这份」或「都留着」（决定会记住，下次扫描仍然生效）。搬走的文件进 `.amane_wash` 回收站，可以还原或清理。

### 任务（`/tasks`）

![任务（`/tasks`）](docs/screenshots/tasks.png)

每个任务给一句话结果摘要（`取到 0 / 缺 2`、`生成 0 / 跳过 1`、`缺 6`），用颜色区分「正常 / 需要看一眼 / 失败」。逐文件的字幕与转写都是子任务，打开「含子任务」就能直接看到它们，不用先展开父节点。

### 维护（`/maintenance`）

![维护（`/maintenance`）](docs/screenshots/maintenance.png)

NFO 修补、演员头像校验、超分三张卡按库触发，跑完自动刷新任务列表。

### 设置 · 洗版

![设置 · 洗版](docs/screenshots/settings-wash.png)

洗版偏好可以多选并排序（档位 → 字幕 → 码率 → 体积 → 容器），自动执行只在「档位更优、字幕不更差、时长接近、体积差达到阈值」时才动手，拿不准就只出候选。

### 设置 · 通知

![设置 · 通知](docs/screenshots/settings-notify.png)

四种渠道（webhook / bark / serverchan / telegram），周报内容按段勾选（队列 / 任务类型 / 库 / 洗版 / 转移），下面是发送记录。

### 设置 · 留痕

![设置 · 留痕](docs/screenshots/settings-audit.png)

写操作留痕：谁、什么时候、把什么改成了什么。401/403 不落库，也不记录请求体。

### 设置 · 环境变量

![设置 · 环境变量](docs/screenshots/settings-env.png)

数据目录下 `.env` 的可视化编辑：可编辑 / 只读 / 被容器环境变量接管三类分开显示，敏感值以 `***` 回显、回写时保留原值；保存前先用 `ColdSettings` 预校验，写不进去就整体 422，不会留下半份坏配置。

### 媒体库（`/libraries`）

![媒体库（`/libraries`）](docs/screenshots/libraries.png)

库根与三个转移目录（待刮削输入、成功、失败）、`keep_source_dirs`（搬空后保留来源目录）、按库触发字幕 / 洗版 / 刷新。

## 版本号与命名约定

从 `v0.31.0-enhance.6` 起，四个地方用同一套编号，一眼能对上：

| 地方 | 形式 | 例子 |
|---|---|---|
| 镜像标签 | `<上游版本>-enhance.<序号>` | `amane-enhance:0.32.0-enhance.3` |
| Release 标签 | `v<同上>` | `v0.32.0-enhance.3` |
| Release 资产 | `amane-enhance-<同上>.tar.gz` | `amane-enhance-0.32.0-enhance.3.tar.gz` |
| 页面「版本」/ `/api/health` | `<上游版本>+enhance.<序号>` | `0.32.0+enhance.1` |

- 序号是「同一上游版本内的第 n 次发版」，上游升版后重置为 `.1`。
- 源码提交号不参与命名，只写进镜像 label `org.opencontainers.image.revision`（`docker inspect` 可查）。
- `v0.31.0-enhance.1` 到 `.4` 是旧命名（资产名带提交号），仅留档，不再沿用。

## 下载

两种拿法。

**① GHCR（推荐，日常升级不用记版本号）**

```bash
docker pull ghcr.io/hufangchao123/amane-enhance:latest
```

compose 里 `image:` 写同一个地址即可（样例默认就是 `${AMANE_TAG:-latest}`）。以后升级只要：

```bash
docker compose pull && docker compose up -d
```

`latest` 每次发版都会被覆盖成最新构建；具体版本号（`0.32.0-enhance.3` 这种）用来锁定与回滚。

**② 发布包（离线/内网）**

每个版本的纯净镜像（不含配置、数据库、密钥与媒体文件）也发布在
[Releases](https://github.com/hufangchao123/amane-enhance/releases)，资产名形如 `amane-enhance-<上游版本>-enhance.<序号>.tar.gz`（当前 `amane-enhance-0.32.0-enhance.3.tar.gz`）。

```bash
curl -fLO https://github.com/hufangchao123/amane-enhance/releases/download/v0.32.0-enhance.3/amane-enhance-0.32.0-enhance.3.tar.gz
gunzip -c amane-enhance-0.32.0-enhance.3.tar.gz | docker load     # → amane-enhance:0.32.0-enhance.3（1.52 GB）
AMANE_TAG=0.32.0-enhance.3 docker compose -f deploy/docker-compose.yml up -d   # 用 tar 包时写具体标签；先按自己的路径改 volume
```

实测：357 MB 资产直连下载约 12 秒；**不要给下载套代理**（经代理只有几十 KB/s）。完整步骤与踩坑见 [`docs/部署指南.md`](docs/部署指南.md)。

也可以自己从源码构建：`notes/BUILD-VM.md` 里有覆盖层构建、ffmpeg 安装与镜像层数上限这几条细节。

## 部署形态

镜像名以 `amane-enhance` 开头、标签是 `<上游版本>-enhance.<序号>`，和上游的 `ghcr.io/sqzw-x/amane` 一眼能分开；应用内版本号对应 `<上游版本>+enhance.<序号>`（例如 `0.32.0+enhance.1`），页脚与 `/api/health` 都能看到。

拿镜像有两条路：

```bash
# 推荐：直接从 GitHub 容器仓库拉（公开，无需登录）
docker pull ghcr.io/hufangchao123/amane-enhance:latest

# 或者：离线发布包（380 MB，Release 页面下载）
gunzip -c amane-enhance-0.32.0-enhance.3.tar.gz | docker load
```

> 别写 `docker pull amane` —— 不带仓库地址会去 Docker Hub 找 `library/amane`，我们的镜像不在那里，只会得到 `context deadline exceeded`。

完整步骤见 **[`docs/部署指南.md`](docs/部署指南.md)**（含逐条验证清单与故障排查）；compose 样例见 [`deploy/docker-compose.yml`](deploy/docker-compose.yml)，**容器名固定为 `amane`**：

```yaml
services:
  amane:
    # 默认 :latest，新版本发布后 `docker compose pull` 即可升级；想锁版本/回滚设 AMANE_TAG=0.32.0-enhance.3
    image: ghcr.io/hufangchao123/amane-enhance:${AMANE_TAG:-latest}   # 必须带仓库地址，裸名会去 Docker Hub
    container_name: amane
    user: "1000:1000"
    network_mode: bridge        # 必须写：默认网络到不了同网段的转写服务
    ports:
      - "8001:8000"
    volumes:
      - ./data:/data
      - /path/to/media:/media
    environment:
      AMANE_DATA_DIR: /data
      AMANE_LOG_DIR: /data/logs
      # 媒体目录白名单: 写容器内路径, 多个用英文逗号. 每加一个 volumes 映射就要补一个
      #   AMANE_SAFE_DIRS: ALLOW_ALL      # 放行所有(不限制, 最省事)
      #   AMANE_SAFE_DIRS: /media         # 放行 media
      AMANE_SAFE_DIRS: /media
      TZ: Asia/Shanghai
```

- **镜像构建**：以上游官方镜像为基（`FROM ghcr.io/sqzw-x/amane:<版本>`，依赖齐全、层数少）→ 删掉 `site-packages/amane` 与 `web/dist` → 放入本仓库的 `src/amane` 与构建好的 `web/dist` → 重建 `RECORD` → 以非 root 用户运行。别再层层叠加旧的自建镜像：层数会累积，超过 120 层后 `docker load` 会报 `max depth exceeded`。
- 上游镜像不含 `ffmpeg`（本地转写要抽音轨），构建时 `apt-get install -y --no-install-recommends ffmpeg` 即可。
- **转写（可选）**：站点都没有字幕时才需要，Whisper 服务单独部署，仓库给了 [`deploy/whisper-compose.yml`](deploy/whisper-compose.yml)；起好后在「设置 → 字幕 → 本地转写」填 `http://172.17.0.1:18000/v1`。步骤与坑见部署指南 §3.1。
- 升级只需改 `image:` 再 `docker compose up -d --force-recreate`；数据在 `/data`（SQLite + 配置 + 日志 + 资源），媒体在 `/media`。
- 启动时自动跑数据库迁移，迁移前自动备份。生成的 token 在 `/data/token`（`0600`），启动日志只打印指纹不打印明文。

## 文档

| 文件 | 内容 |
|---|---|
| [`docs/部署指南.md`](docs/部署指南.md) | 从拉镜像（GHCR 或发布包）到跑起来的最短路径：compose、首次配置、**验证清单**、升级回滚、备份恢复、故障排查（含实测记录） |
| [`docs/功能与运维手册.md`](docs/功能与运维手册.md) | 操作口径的完整手册（25 节）：部署形态、数据模型、入库链路、任务体系、刮削与整理、洗版、字幕、NFO、头像、刷库、通知、留痕、助理、定时任务、配置总表、维护任务、备份恢复、版本升级、安全、已知边界、故障速查、插件 |
| [`docs/插件开发指南.md`](docs/插件开发指南.md) | 第三方元数据源与播放源插件的目录约定、最小示例、契约、生命周期 |
| [`docs/插件与内置功能边界.md`](docs/插件与内置功能边界.md) | 一项能力该做成插件还是内置的判据（一句话标准 + 五问决策树） |
| [`docs/dev/`](docs/dev/) | 各子系统实现说明（上游保留） |

手册里的路径、地址都是示例，按自己的部署替换；文中不含任何站点凭据或内网地址。

## 许可

上游为 GPL-3.0，本分支同样以 [GPL-3.0](LICENSE) 发布，保留上游版权与许可声明。上游的功能说明、使用文档与更新日志见 [sqzw-x/amane](https://github.com/sqzw-x/amane)。

