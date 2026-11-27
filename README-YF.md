# 抖音查询 HTTP 服务

## 本地启动

在项目目录安装依赖并启动服务。

```bash
python -m pip install -r requirements.txt
python app.py
```

服务默认监听 `0.0.0.0:5000`。

## 查询接口

五个接口都接收 POST JSON，请在请求体的 `cookie` 字段传入该账号的完整抖音登录 Cookie。建议在 `yanfang` 可访问的内网运行。

| 接口 | 参数（除 `cookie` 外） | `data` 内容 |
| --- | --- | --- |
| `/api/video/search` | `query`，可选 `offset`（默认 0）、`count`（默认 16）、`search_id`、`sort_type`、`publish_time` | `videos`、`has_more`、下一页 `offset` 和 `search_id` |
| `/api/user/videos/page` | `sec_uid` 或 `user_url`，可选 `cursor`（默认 0） | `videos`、`has_more`、下一页 `cursor` |
| `/api/video/info` | `aweme_id` 或 `video_url` | 单条作品详情 |
| `/api/video/comments/page` | `aweme_id` 或 `video_url`，可选 `cursor`（默认 0） | 一级 `comments`、`has_more`、下一页 `cursor` |
| `/api/user/resolve` | `user_url` | `sec_uid` 和规范化主页 `user_url` |

`user_url` 和 `video_url` 支持抖音长链及 `v.douyin.com` 分享短链。短链解析通过公开跳转获取目标地址。接口返回 `{"code":0,"msg":"success","data":...}`，参数或上游查询错误返回 `{"code":-1,"msg":"具体错误","data":null}`，两者均为 HTTP 200。作品和评论保留抖音条目结构，调用方可以直接读取 `aweme_id`、`create_time`、`statistics.comment_count`、`cid`、`text`、`user` 等字段。

当 `has_more` 为 `true` 时，将响应里的 `cursor` 传到下一次请求。搜索翻页需要同时传回 `offset` 和 `search_id`，并使用同一个关键词、筛选条件和账号。`sort_type` 可传 `0`（综合）、`1`（最多点赞）、`2`（最新发布），`publish_time` 可传 `0`（不限）、`1`、`7` 或 `180`（天）。两项默认 `0`。作者作品和评论分别沿用项目单页请求的 18 条和 5 条，实际条数以响应为准。长数字 ID 和分页字段建议作为字符串传递。

```bash
curl -s http://127.0.0.1:5000/api/video/search \
  -H 'Content-Type: application/json' \
  -d '{"cookie":"sessionid=REPLACE_WITH_FULL_COOKIE","query":"二手房","sort_type":"2","publish_time":"7"}'
```

## 构建和推送镜像

登录阿里云镜像仓库后，在 Bash 中运行 `bash build-push.sh`。脚本使用镜像 `registry.cn-shanghai.aliyuncs.com/yanfang/spider-douyin:1.0.0`，可用 `TAG=1.0.1 bash build-push.sh` 指定版本。容器启动时运行 HTTP 服务，容器内端口为 5000。

```bash
docker run --rm -p 127.0.0.1:5001:5000 registry.cn-shanghai.aliyuncs.com/yanfang/spider-douyin:1.0.0
```
