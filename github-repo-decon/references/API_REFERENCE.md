# GitHub API 参考文档

## 认证

所有请求需要在 header 中携带：

```
Authorization: Bearer $GITHUB_TOKEN
Accept: application/vnd.github.v3+json
```

## 核心接口

### 1. 获取仓库信息

```
GET /repos/{owner}/{repo}
```

**响应字段：**
- `name`: 仓库名称
- `full_name`: 完整名称（owner/repo）
- `description`: 描述
- `language`: 主要语言
- `languages_url`: 语言分布 API URL
- `default_branch`: 默认分支
- `size`: 仓库大小（KB）
- `stargazers_count`: Stars 数量
- `forks_count`: Forks 数量
- `open_issues_count`: 开放 Issue 数量
- `license`: License 信息
- `created_at`: 创建时间
- `updated_at`: 更新时间
- `pushed_at`: 最近推送时间
- `html_url`: 仓库网页 URL
- `clone_url`: Git 克隆 URL

### 2. 获取 README

```
GET /repos/{owner}/{repo}/readme
```

**查询参数：**
- `ref`: 分支名或 commit SHA

**响应字段：**
- `name`: 文件名
- `path`: 文件路径
- `encoding`: 编码方式（base64）
- `content`: Base64 编码的内容
- `size`: 文件大小（字节）

### 3. 获取目录内容

```
GET /repos/{owner}/{repo}/contents/{path}
```

**查询参数：**
- `ref`: 分支名或 commit SHA

**响应（目录）：**
返回数组，每个元素包含：
- `name`: 文件名/目录名
- `path`: 完整路径
- `type`: `file` 或 `dir`
- `size`: 大小（字节）
- `url`: API URL
- `html_url`: 网页 URL
- `download_url`: 下载 URL

**响应（文件）：**
返回对象，额外包含：
- `encoding`: 编码方式（base64）
- `content`: Base64 编码的内容

### 4. 获取语言分布

```
GET /repos/{owner}/{repo}/languages
```

**响应：**
```json
{
  "Python": 100000,
  "JavaScript": 50000,
  "HTML": 20000
}
```

### 5. 获取 Tags

```
GET /repos/{owner}/{repo}/tags?per_page=10
```

**响应：**
```json
[
  {
    "name": "v1.0.0",
    "commit": { "sha": "...", "url": "..." },
    "zipball_url": "...",
    "tarball_url": "..."
  }
]
```

## 速率限制

- 未认证：60 次/小时
- 认证：5000 次/小时

检查剩余配额：
```
GET /rate_limit
```

响应：
```json
{
  "rate": {
    "limit": 5000,
    "remaining": 4999,
    "reset": 1234567890
  }
}
```

## 错误码

| HTTP 状态码 | 说明 |
|------------|------|
| 200 | 成功 |
| 301 | 永久重定向 |
| 304 | 未修改（缓存） |
| 404 | 资源不存在 |
| 422 | 验证失败 |

常见业务错误：
- `Repository not found`: 仓库不存在或私有
- `Bad credentials`: Token 无效
- `API rate limit exceeded`: 超出速率限制
