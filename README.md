# astrbot_plugin_user_persona_bind

AstrBot 用户人格绑定插件 —— 让不同用户永久绑定不同人格。

用户 A 发消息 → 始终用人格 A 回复  
用户 B 发消息 → 始终用人格 B 回复  
跨群聊、跨私聊均生效。

## 原理

利用 AstrBot 原生的 `session_service_config` 机制，在 `on_llm_request` 钩子中根据消息发送者注入对应的 `persona_id`，由核心的 `PersonaManager.resolve_selected_persona()` 自动匹配对应人格。

## 安装

将插件文件夹放入 AstrBot 的 `data/plugins/` 目录，重启即可。

```bash
cd data/plugins
git clone https://github.com/Tsukigakure-gawa/astrbot_plugin_user_persona_bind.git
docker restart astrbot
```

## 使用

### 用户指令

| 命令 | 说明 |
|---|---|
| `/人格列表` | 查看系统中所有可用人格 |
| `/绑定人格 <人格ID>` | 将自己绑定到指定人格 |
| `/解绑人格` | 解除绑定，恢复默认人格 |
| `/我的人格` | 查看当前绑定的人格 |

### 管理员指令

| 命令 | 说明 |
|---|---|
| `/强制绑定 <平台> <用户ID> <人格ID>` | 强制为某用户绑定人格 |
| `/强制解绑 <平台> <用户ID>` | 强制解除某用户的绑定 |
| `/绑定列表` | 查看所有绑定关系 |

### 配置管理员

在插件配置中设置 `admin_users` 列表，填入管理员的 `sender_id`。留空则不限制。

## 依赖

- AstrBot >= 4.0.0
- 无需额外 pip 依赖

## License

MIT
