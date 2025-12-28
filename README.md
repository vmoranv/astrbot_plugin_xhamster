# AstrBot XHamster 插件

一个用于 AstrBot 的 XHamster 视频搜索和信息查询插件。

## 功能特性

- 🔍 搜索视频
- 📹 获取视频详细信息（含封面打码）
- 📺 获取频道信息
- 👤 获取创作者信息
- ⭐ 获取色情明星信息
- 🎬 获取短视频信息
- 📋 获取频道/创作者/明星的视频列表
- 🖼️ 自动缓存清理
- 🔒 封面图片打码保护

## 命令列表

### 视频搜索

```
/xh_search 关键词 [页数]
```

**示例：**
```
/xh_search japanese 2
```

### 获取视频信息

```
/xh_video 视频ID
```

**示例：**
```
/xh_video abc123
```

### 获取频道信息

```
/xh_channel 频道ID
```

**示例：**
```
/xh_channel my-channel
```

### 获取创作者信息

```
/xh_creator 创作者ID
```

**示例：**
```
/xh_creator creator-name
```

### 获取明星信息

```
/xh_pornstar 明星ID
```

**示例：**
```
/xh_pornstar star-name
```

### 获取短视频信息

```
/xh_short 短视频ID
```

**示例：**
```
/xh_short short123
```

### 获取频道视频列表

```
/xh_channel_videos 频道ID [页数]
```

**示例：**
```
/xh_channel_videos my-channel 2
```

### 获取创作者视频列表

```
/xh_creator_videos 创作者ID [页数]
```

**示例：**
```
/xh_creator_videos creator-name 2
```

### 获取明星视频列表

```
/xh_pornstar_videos 明星ID [页数]
```

**示例：**
```
/xh_pornstar_videos star-name 2
```

### 获取频道短视频列表

```
/xh_shorts 频道ID [页数]
```

**示例：**
```
/xh_shorts my-channel 2
```

## 注意事项

1. **ID 获取**：所有命令只需要提供 ID 部分，完整的 URL 会自动拼接
2. **缓存清理**：每次发送新消息前会自动清理上一次的缓存文件
3. **封面打码**：视频封面会自动进行高斯模糊处理，保护隐私
4. **代理支持**：如需使用代理，请在 [`conf.json`](conf.json) 中配置
5. **消息格式**：所有文本消息末尾会自动添加零宽空格 `\u200E` 以防止被 strip()

## 支持

如有问题或建议，请访问 [AstrBot 帮助文档](https://astrbot.app)

## 许可证

请参阅 [LICENSE](LICENSE) 文件。
