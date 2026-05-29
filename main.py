"""
astrbot_plugin_user_persona_bind
用户人格绑定插件 —— 让不同用户永久绑定不同人格。
用户 A 始终用人格 A，用户 B 始终用人格 B，跨群聊生效。
"""

import json
import os
from pathlib import Path

from astrbot.api.event import filter, AstrMessageEvent
from astrbot.api.star import Context, Star, register
from astrbot.api import logger
from astrbot.api import sp


@register(
    "astrbot_plugin_user_persona_bind",
    "lveyue",
    "用户人格绑定插件：让不同用户永久绑定不同人格，用户 A 始终用人格 A",
    "1.0.0",
)
class UserPersonaBind(Star):
    def __init__(self, context: Context, config: dict):
        super().__init__(context)

        # AstrBot v4 wraps config values in {"value": ...}
        if config:
            first_val = next(iter(config.values()), None)
            if isinstance(first_val, dict) and "value" in first_val:
                self.config = {
                    k: v.get("value", v) if isinstance(v, dict) else v
                    for k, v in config.items()
                }
            else:
                self.config = config
        else:
            self.config = {}

        # Data directory
        self.data_dir = Path("data/plugin_data/user_persona_bind")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.bindings_file = self.data_dir / "bindings.json"
        self.bindings: dict[str, str] = self._load_bindings()

        # Admin user IDs (sender_id) who can manage others' bindings
        self.admin_users: list[str] = self.config.get("admin_users", [])

        logger.info(
            f"[用户人格绑定] 插件已加载，当前 {len(self.bindings)} 个绑定"
        )

    # ── persistence ──────────────────────────────────────────────

    def _load_bindings(self) -> dict[str, str]:
        if self.bindings_file.exists():
            try:
                return json.loads(self.bindings_file.read_text())
            except Exception:
                return {}
        return {}

    def _save_bindings(self):
        self.bindings_file.write_text(
            json.dumps(self.bindings, ensure_ascii=False, indent=2)
        )

    def _get_user_key(self, event: AstrMessageEvent) -> str:
        """返回跨平台唯一的用户标识键。"""
        platform = event.get_platform_name()
        sender_id = event.get_sender_id()
        return f"{platform}:{sender_id}"

    # ── LLM hook: inject persona before each request ─────────────

    @filter.on_llm_request(priority=-100)
    async def on_llm_request(self, event: AstrMessageEvent, req):
        """在每个 LLM 请求前，根据发送者注入对应人格。"""
        user_key = self._get_user_key(event)
        if user_key not in self.bindings:
            return

        persona_id = self.bindings[user_key]
        umo = event.unified_msg_origin

        try:
            existing = await sp.get_async(
                scope="umo",
                scope_id=umo,
                key="session_service_config",
                default={},
            )
            existing = existing or {}
            existing["persona_id"] = persona_id
            await sp.set_async(
                scope="umo",
                scope_id=umo,
                key="session_service_config",
                value=existing,
            )
            logger.debug(
                f"[用户人格绑定] 请求注入: {user_key} → {persona_id}"
            )
        except Exception as e:
            logger.error(f"[用户人格绑定] 注入失败: {e}")

    # ── commands ─────────────────────────────────────────────────

    @filter.command("绑定人格")
    async def cmd_bind(self, event: AstrMessageEvent, persona_id: str = ""):
        """绑定人格: /绑定人格 <人格ID>"""

        if not persona_id.strip():
            yield event.plain_result(
                "用法: /绑定人格 <人格ID>\n"
                "先用 /人格列表 查看可用人格，或去 WebUI → 人设管理 创建。"
            )
            return

        user_key = self._get_user_key(event)
        self.bindings[user_key] = persona_id.strip()
        self._save_bindings()
        yield event.plain_result(
            f"✅ 已将你的人格绑定为: {persona_id}\n下次对话即生效。"
        )

    @filter.command("解绑人格")
    async def cmd_unbind(self, event: AstrMessageEvent):
        """解除绑定: /解绑人格"""

        user_key = self._get_user_key(event)
        if user_key not in self.bindings:
            yield event.plain_result("你还没有绑定人格，无需解绑。")
            return

        old = self.bindings.pop(user_key)
        self._save_bindings()

        # 清理 session_service_config
        try:
            umo = event.unified_msg_origin
            existing = await sp.get_async(
                scope="umo",
                scope_id=umo,
                key="session_service_config",
                default={},
            )
            if existing:
                existing.pop("persona_id", None)
                await sp.set_async(
                    scope="umo",
                    scope_id=umo,
                    key="session_service_config",
                    value=existing,
                )
        except Exception:
            pass

        yield event.plain_result(
            f"✅ 已解除人格绑定 (原: {old})，恢复默认人格。"
        )

    @filter.command("我的人格")
    async def cmd_my_persona(self, event: AstrMessageEvent):
        """查看绑定: /我的人格"""

        user_key = self._get_user_key(event)
        if user_key in self.bindings:
            yield event.plain_result(
                f"你当前绑定的人格: {self.bindings[user_key]}"
            )
        else:
            yield event.plain_result(
                "你还没有绑定人格，使用默认人格。\n"
                "绑定: /绑定人格 <人格ID>"
            )

    @filter.command("人格列表")
    async def cmd_list_personas(self, event: AstrMessageEvent):
        """列出系统中可用人格: /人格列表"""

        try:
            pm = self.context.persona_manager
            personas = pm.personas
            if not personas:
                yield event.plain_result(
                    "系统中还没有创建任何人格。\n"
                    "请去 WebUI → 人设管理 创建。"
                )
                return

            lines = ["📋 可用人格:"]
            for i, p in enumerate(personas, 1):
                lines.append(f"  {i}. {p.persona_id}")
            yield event.plain_result("\n".join(lines))
        except Exception as e:
            yield event.plain_result(f"获取人格列表失败: {e}")

    # ── admin commands ───────────────────────────────────────────

    def _check_admin(self, event: AstrMessageEvent) -> bool:
        if not self.admin_users:
            return True  # 未配置管理员时允许所有人
        return event.get_sender_id() in self.admin_users

    @filter.command("强制绑定")
    async def cmd_force_bind(
        self, event: AstrMessageEvent,
        target_platform: str = "",
        target_user: str = "",
        persona_id: str = "",
    ):
        """管理员强制绑定: /强制绑定 <平台名> <用户ID> <人格ID>"""

        if not self._check_admin(event):
            yield event.plain_result("❌ 权限不足。")
            return

        if not target_platform or not target_user or not persona_id:
            yield event.plain_result(
                "用法: /强制绑定 <平台名> <用户ID> <人格ID>\n"
                "示例: /强制绑定 qq_official webhook 123456789 猫娘"
            )
            return

        user_key = f"{target_platform}:{target_user}"
        self.bindings[user_key] = persona_id.strip()
        self._save_bindings()
        yield event.plain_result(
            f"✅ 已绑定: {user_key} → {persona_id}"
        )

    @filter.command("强制解绑")
    async def cmd_force_unbind(
        self, event: AstrMessageEvent,
        target_platform: str = "",
        target_user: str = "",
    ):
        """管理员强制解绑"""

        if not self._check_admin(event):
            yield event.plain_result("❌ 权限不足。")
            return

        if not target_platform or not target_user:
            yield event.plain_result(
                "用法: /强制解绑 <平台名> <用户ID>"
            )
            return

        user_key = f"{target_platform}:{target_user}"
        if user_key not in self.bindings:
            yield event.plain_result("该用户未绑定人格。")
            return

        old = self.bindings.pop(user_key)
        self._save_bindings()
        yield event.plain_result(
            f"✅ 已解除: {user_key} → {old}"
        )

    @filter.command("绑定列表")
    async def cmd_list_bindings(self, event: AstrMessageEvent):
        """管理员查看所有绑定"""

        if not self._check_admin(event):
            yield event.plain_result("❌ 权限不足。")
            return

        if not self.bindings:
            yield event.plain_result("当前没有任何绑定。")
            return

        lines = ["📋 当前绑定:"]
        for uk, pid in self.bindings.items():
            lines.append(f"  {uk} → {pid}")
        yield event.plain_result("\n".join(lines))
