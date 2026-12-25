"""
HTTP 客户端模块

业务说明：
本模块负责封装对 go_ai_talk 兄弟仓服务的 HTTP 调用。
包括历史服务（history-service）、设备服务（device-service）与 voice-service（进行中 ETA 等）。

设计思路：
1. 使用 httpx 作为异步 HTTP 客户端
2. 封装常用的 API 调用方法
3. 统一错误处理和日志记录
4. 支持超时配置和重试机制
"""

import logging
from typing import Any, Dict, List, Optional

import httpx

from app.config.settings import settings

# 初始化日志记录器
logger = logging.getLogger(__name__)


def _to_str_id(value: Any) -> str:
    """
    将 Go 侧事件/父级 ID 转为字符串。

    None 或缺失映射为空串，禁止产生字面量 \"None\"。
    """
    if value is None:
        return ""
    return str(value)


class HttpClient:
    """
    HTTP 客户端类

    业务说明：
    提供对 go_ai_talk 兄弟仓服务的 HTTP 调用能力。
    封装历史服务和设备服务的常用 API。
    采用延迟初始化模式，import 阶段不创建连接，第一次调用时才初始化。
    """

    def __init__(self):
        """
        初始化 HTTP 客户端（轻量初始化，延迟创建连接）

        业务逻辑：
        1. 仅设置初始化标记和线程锁，不创建 httpx 客户端
        2. 实际初始化在第一次调用公共方法时通过 _ensure_initialized() 执行
        3. 延迟初始化的目的：避免 import 阶段创建连接，提升服务启动健壮性
        """
        # 初始化标记（False 表示尚未初始化）
        self._initialized = False

        # 线程锁，确保并发安全的延迟初始化
        import threading
        self._init_lock = threading.Lock()

    def _ensure_initialized(self):
        """
        确保 HTTP 客户端已初始化（延迟创建）

        业务逻辑：
        第一次调用时创建 httpx.AsyncClient 实例。
        使用双重检查锁定确保并发安全。
        """
        # 第一次检查：无锁快速路径
        if self._initialized:
            return

        # 获取锁
        with self._init_lock:
            # 第二次检查：确保只有一个线程执行初始化
            if not self._initialized:
                # 创建 httpx 异步客户端
                self._client = httpx.AsyncClient(
                    timeout=httpx.Timeout(30.0),  # 请求超时时间
                    limits=httpx.Limits(
                        max_connections=10,  # 最大连接数
                        max_keepalive_connections=5,  # 最大长连接数
                    ),
                    follow_redirects=True,  # 自动跟随重定向
                )

                # 标记初始化完成
                self._initialized = True

    @staticmethod
    def _unwrap_go_data(body: Any) -> Any:
        """
        解包 GoFrame 标准响应中的 data 载荷

        业务逻辑：
        Go 侧 HTTP 响应一般为 { "code", "message", "data": <payload> }。
        业务字段在 data 内；若根对象无 data 键，则将根对象视为载荷（兼容非标准响应）。

        Args:
            body: response.json() 得到的根对象

        Returns:
            业务载荷（通常为 dict 或 list）
        """
        if isinstance(body, dict) and "data" in body:
            return body.get("data")
        return body

    @classmethod
    def _extract_go_list(cls, body: Any) -> List[Any]:
        """
        从 GoFrame 响应中提取 list 字段

        业务逻辑：
        1. 先解包 data 载荷
        2. 若载荷为 dict，取其中的 list
        3. 若载荷本身为 list，直接返回
        4. 否则返回空列表

        Args:
            body: response.json() 得到的根对象

        Returns:
            业务列表
        """
        payload = cls._unwrap_go_data(body)
        if isinstance(payload, list):
            return payload
        if isinstance(payload, dict):
            raw_list = payload.get("list", [])
            return raw_list if isinstance(raw_list, list) else []
        return []

    async def get_event_dictionary(self) -> List[Dict[str, Any]]:
        """
        获取事件字典列表

        业务逻辑：
        1. 确保 HTTP 客户端已初始化（延迟创建）
        2. 调用 history-service 的事件字典 API，获取所有可用的事件类型。
        用于意图分析时匹配事件名称。

        Returns:
            事件字典列表，格式为 [{"event_name": "...", "keywords": [...]}, ...]

        Raises:
            httpx.HTTPError: HTTP 请求失败
        """
        # 确保 HTTP 客户端已初始化（延迟创建）
        self._ensure_initialized()

        # 构建请求 URL（对齐 go_ai_talk 的 history-service 实际接口）
        url = f"{settings.history_service_url}/device/history/api/event/options"

        try:
            # 发起 GET 请求
            response = await self._client.get(url)

            # 检查响应状态码
            response.raise_for_status()

            # 从 GoFrame 包装的 data.list 提取列表
            raw_list = self._extract_go_list(response.json())

            # 将 go 侧 camelCase 字段转换为 Python 侧 snake_case；
            # event_id / parent_id 强制为 str，避免 JSON number 造成下游 int/str 漂移
            result = []
            for item in raw_list:
                # 预约标志：与 Flutter isAppointment 对齐，供预测旁路
                is_appt = item.get("isAppointment")
                if is_appt is None:
                    is_appt = item.get("is_appointment")
                result.append({
                    "event_id": _to_str_id(item.get("id")),
                    "event_name": item.get("name"),
                    "event_type": item.get("eventType"),
                    "unit": item.get("unit"),
                    "extra_names": item.get("extraNames"),
                    "parent_id": _to_str_id(item.get("parentId")),
                    "is_appointment": is_appt,
                })

            return result

        except httpx.HTTPError as e:
            # 记录错误日志
            logger.error(f"获取事件字典失败: {str(e)}")
            raise

    async def get_history_events(
        self,
        device_no: str,
        start_time: Optional[int] = None,
        end_time: Optional[int] = None,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        获取历史事件列表

        业务逻辑：
        1. 确保 HTTP 客户端已初始化（延迟创建）
        2. 调用 history-service 的历史记录 API，获取指定设备的历史事件。
        支持时间范围和数量限制。

        Args:
            device_no: 设备编号
            start_time: 开始时间戳（可选）
            end_time: 结束时间戳（可选）
            limit: 返回数量限制（可选）

        Returns:
            历史事件列表

        Raises:
            httpx.HTTPError: HTTP 请求失败
        """
        # 确保 HTTP 客户端已初始化（延迟创建）
        self._ensure_initialized()

        # 构建请求 URL（对齐 go_ai_talk 的 history-service 实际接口）
        url = f"{settings.history_service_url}/device/history/api/v2/list"

        # 构建查询参数（go 侧用 query 参数）
        params: Dict[str, Any] = {
            "deviceNo": device_no,
        }

        # 添加可选参数
        if start_time is not None:
            params["startTime"] = start_time
        if end_time is not None:
            params["endTime"] = end_time
        if limit is not None:
            params["limit"] = limit

        try:
            # 发起 GET 请求
            response = await self._client.get(url, params=params)

            # 检查响应状态码
            response.raise_for_status()

            # 从 GoFrame 包装的 data.list 提取列表
            return self._extract_go_list(response.json())

        except httpx.HTTPError as e:
            # 记录错误日志
            logger.error(f"获取历史事件失败: device_no={device_no}, error={str(e)}")
            raise

    async def get_filtered_history_events(
        self,
        device_no: str,
        event_ids: Optional[List[str]] = None,
        start_time: Optional[int] = None,
        end_time: Optional[int] = None,
        limit: Optional[int] = None,
        remark: Optional[str] = None,
        ignore_time_range: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        按条件筛选历史记录

        业务逻辑：
        1. 确保 HTTP 客户端已初始化（延迟创建）
        2. 调用 history-service 的筛选 API，按事件ID列表和时间范围筛选历史记录。
        事件ID是稳定标识（事件名会变但ID不变），因此使用 event_ids 而非 event_names。
        支持不传 event_ids（返回所有事件类型）、不传时间范围（不限制时间）。
        ignore_time_range 为真时透传 Go query ignoreTimeRange=true，强制忽略已填时间窗
        （用于「上一次」等点查，避免 LLM 猜测区间踩空）；为假不写该键，行为与现网一致。

        Args:
            device_no: 设备编号
            event_ids: 事件ID字符串列表，为空表示所有事件类型
            start_time: 开始时间戳（Unix秒，可选）
            end_time: 结束时间戳（Unix秒，可选）
            limit: 返回数量上限（可选，默认100）
            remark: 备注模糊关键词（可选；空则不按备注过滤）
            ignore_time_range: 为真时 Go 忽略 startTime/endTime；默认 false

        Returns:
            筛选后的历史事件列表

        Raises:
            httpx.HTTPError: HTTP 请求失败
        """
        # 确保 HTTP 客户端已初始化（延迟创建）
        self._ensure_initialized()

        # 构建请求 URL
        url = f"{settings.history_service_url}/device/history/api/filter"

        # 构建查询参数
        params: Dict[str, Any] = {
            "deviceNo": device_no,
        }

        # 添加事件ID参数（逗号分隔字符串；Go 侧再解析为 int64）
        if event_ids and len(event_ids) > 0:
            params["eventIds"] = ",".join(str(eid) for eid in event_ids)

        # 添加时间范围参数
        if start_time is not None:
            params["startTime"] = start_time
        if end_time is not None:
            params["endTime"] = end_time

        # 添加数量限制
        if limit is not None:
            params["limit"] = limit

        # 备注模糊：Go 侧排除空/NULL 行，并与 eventIds AND
        if remark and str(remark).strip():
            params["remark"] = str(remark).strip()

        # 仅 true 时写 query，减噪音；与 Go remote 透传风格一致
        if ignore_time_range:
            params["ignoreTimeRange"] = "true"

        try:

            # 打印请求接口和参数
            logger.info(f"筛选历史记录请求接口: {url}, 参数: {params}")

            # 发起 GET 请求
            response = await self._client.get(url, params=params)

            # 检查响应状态码
            response.raise_for_status()

            # 从 GoFrame 包装的 data.list 提取列表
            return self._extract_go_list(response.json())

        except httpx.HTTPError as e:
            # 记录错误日志
            logger.error(
                f"筛选历史记录失败: device_no={device_no}, "
                f"event_ids={event_ids}, error={str(e)}"
            )
            raise

    async def batch_history_events(
        self,
        device_no: str,
        items: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        一次批量增/改/删/结束历史记录。

        业务逻辑：
        调用 history-service POST /device/history/api/event/batch。
        部分成功时仍返回 200，results[] 带每条 ok/reason/id。
        Python 不直连数据库。

        Args:
            device_no: 设备编号
            items: 操作列表，每项含 op/action/eventId 等（camel 与 Go 契约对齐）

        Returns:
            results 列表（index/ok/reason/id）

        Raises:
            httpx.HTTPError: HTTP 请求失败
        """
        self._ensure_initialized()
        url = f"{settings.history_service_url}/device/history/api/event/batch"
        try:
            response = await self._client.post(
                url,
                json={"deviceNo": device_no, "items": items},
            )
            response.raise_for_status()
            payload = self._unwrap_go_data(response.json())
            if isinstance(payload, dict):
                results = payload.get("results") or []
                if isinstance(results, list):
                    return results
            logger.warning(f"批量写历史 data 格式异常: device_no={device_no}")
            return []
        except httpx.HTTPError as e:
            logger.error(f"批量写历史失败: device_no={device_no}, error={str(e)}")
            raise

    async def get_predict_active_eta(
        self, device_no: str, wx_id: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        拉取宝宝进行中计时 ETA 列表（voice internal）。

        业务逻辑：
        1. 调用 GET /voice/internal/api/predict/active-eta?deviceNo=
        2. 请求头带 X-Device-Gateway-Internal-Secret（与 Go 同源密钥）
        3. 解包 GoFrame data.items（不是 list）
        4. voice_url / 密钥 / deviceNo 缺失时返回空列表（由调用方降级，不抛）

        Args:
            device_no: 设备编号

        Returns:
            ETA 条目列表（含 rootEventId/leafEventId/historyId/expectEndAt 等；
            expectEndAt 可空/0 表示无预计结束；无 parentEventName）

        Raises:
            httpx.HTTPError: HTTP 请求失败（配置齐全但仍失败时）
        """
        self._ensure_initialized()
        dn = str(device_no or "").strip()
        base = str(settings.voice_service_url or "").strip().rstrip("/")
        secret = str(settings.device_gateway_internal_secret or "").strip()
        # 缺配置：静默空列表，避免点查整轮失败
        if not dn or not base or not secret:
            logger.warning(
                "跳过进行中 ETA：deviceNo/voice_url/内部密钥缺失 "
                f"deviceNo={dn} hasVoice={bool(base)} hasSecret={bool(secret)}"
            )
            return []

        url = f"{base}/voice/internal/api/predict/active-eta"
        headers = {"X-Device-Gateway-Internal-Secret": secret}
        params: Dict[str, Any] = {"deviceNo": dn}
        # 有正 wxId 才附带，供 Go 按已存选用选轨；无 wxId 仅 deviceNo 读基础轨
        try:
            wx = int(wx_id) if wx_id is not None else 0
        except (TypeError, ValueError):
            wx = 0
        if wx > 0:
            params["wxId"] = wx
        try:
            logger.info(
                f"进行中 ETA GET: {url}, deviceNo={dn}, wxId={params.get('wxId', '')}"
            )
            response = await self._client.get(url, params=params, headers=headers)
            response.raise_for_status()
            payload = self._unwrap_go_data(response.json())
            if isinstance(payload, dict):
                items = payload.get("items")
                if isinstance(items, list):
                    return [x for x in items if isinstance(x, dict)]
            if isinstance(payload, list):
                return [x for x in payload if isinstance(x, dict)]
            logger.warning(f"进行中 ETA data 格式异常: device_no={dn}")
            return []
        except httpx.HTTPError as e:
            logger.error(f"进行中 ETA 拉取失败: device_no={dn}, error={str(e)}")
            raise

    async def get_predict_imminent_pending(
        self, device_no: str, wx_id: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        拉取宝宝即将发生事件 pending 列表（voice internal）。

        业务逻辑：
        1. 调用 GET /voice/internal/api/predict/imminent/pending?deviceNo=
        2. 请求头带 X-Device-Gateway-Internal-Secret（与 active-eta 同源密钥）
        3. 解包 GoFrame data.events（主路径是 events，不是 items）
        4. voice_url / 密钥 / deviceNo 缺失时返回空列表（由调用方降级，不抛）

        Args:
            device_no: 设备编号

        Returns:
            imminent 事件列表（含 eventId/nextAt/title/可选 parentEventName/expect* 等；
            对齐 Go predict-merge-predict-contract，忽略 expectLeafTitle）

        Raises:
            httpx.HTTPError: HTTP 请求失败（配置齐全但仍失败时）
        """
        self._ensure_initialized()
        dn = str(device_no or "").strip()
        base = str(settings.voice_service_url or "").strip().rstrip("/")
        secret = str(settings.device_gateway_internal_secret or "").strip()
        if not dn or not base or not secret:
            logger.warning(
                "跳过 imminent pending：deviceNo/voice_url/内部密钥缺失 "
                f"deviceNo={dn} hasVoice={bool(base)} hasSecret={bool(secret)}"
            )
            return []

        url = f"{base}/voice/internal/api/predict/imminent/pending"
        headers = {"X-Device-Gateway-Internal-Secret": secret}
        params: Dict[str, Any] = {"deviceNo": dn}
        try:
            wx = int(wx_id) if wx_id is not None else 0
        except (TypeError, ValueError):
            wx = 0
        if wx > 0:
            params["wxId"] = wx
        try:
            logger.info(
                f"imminent pending GET: {url}, deviceNo={dn}, wxId={params.get('wxId', '')}"
            )
            response = await self._client.get(url, params=params, headers=headers)
            response.raise_for_status()
            payload = self._unwrap_go_data(response.json())
            if isinstance(payload, dict):
                # 主路径 events；兼容误写成 items 的孪生实现
                events = payload.get("events")
                if isinstance(events, list):
                    return [x for x in events if isinstance(x, dict)]
                items = payload.get("items")
                if isinstance(items, list):
                    return [x for x in items if isinstance(x, dict)]
            if isinstance(payload, list):
                return [x for x in payload if isinstance(x, dict)]
            logger.warning(f"imminent pending data 格式异常: device_no={dn}")
            return []
        except httpx.HTTPError as e:
            logger.error(f"imminent pending 拉取失败: device_no={dn}, error={str(e)}")
            raise

    async def get_appointment_next(
        self, device_no: str, event_id: str
    ) -> int:
        """
        拉取预约事件下次约定（device internal）。

        业务逻辑：
        1. GET {device}/device/internal/api/appointment/next?deviceNo=&eventId=
        2. 头 X-Device-Gateway-Internal-Secret
        3. 解包 data.nextAt；无行/失败返回 0（由调用方降级）

        Args:
            device_no: 设备号
            event_id: 事件字典 id（调用方宜已归根）

        Returns:
            nextAt unix 秒；无效时 0
        """
        self._ensure_initialized()
        dn = str(device_no or "").strip()
        eid = str(event_id or "").strip()
        base = str(settings.device_service_url or "").strip().rstrip("/")
        secret = str(settings.device_gateway_internal_secret or "").strip()
        if not dn or not eid or not base or not secret:
            logger.warning(
                "跳过预约 next：参数/device_url/密钥缺失 "
                f"deviceNo={dn} eventId={eid} hasDevice={bool(base)} hasSecret={bool(secret)}"
            )
            return 0
        try:
            event_id_int = int(eid)
        except ValueError:
            logger.warning("预约 next eventId 非数字: %s", eid)
            return 0
        if event_id_int < 1:
            return 0

        url = f"{base}/device/internal/api/appointment/next"
        headers = {"X-Device-Gateway-Internal-Secret": secret}
        params = {"deviceNo": dn, "eventId": event_id_int}
        try:
            logger.info("预约 next GET: %s deviceNo=%s eventId=%s", url, dn, event_id_int)
            response = await self._client.get(url, params=params, headers=headers)
            response.raise_for_status()
            payload = self._unwrap_go_data(response.json())
            if isinstance(payload, dict):
                raw = payload.get("nextAt")
                if raw is None:
                    raw = payload.get("next_at")
                try:
                    sec = int(raw or 0)
                except (TypeError, ValueError):
                    sec = 0
                return sec if sec > 0 else 0
            return 0
        except httpx.HTTPError as e:
            logger.error(
                "预约 next 拉取失败: device_no=%s event_id=%s error=%s",
                dn,
                eid,
                e,
            )
            return 0

    async def get_baby_profile(self, device_no: str) -> Optional[Dict[str, Any]]:
        """
        获取宝宝画像信息

        业务逻辑：
        1. 确保 HTTP 客户端已初始化（延迟创建）
        2. 调用 device-service 的宝宝画像 API，获取指定设备对应的宝宝信息。
        主要用于获取宝宝生日，计算宝宝年龄。

        Args:
            device_no: 设备编号

        Returns:
            宝宝画像信息，包含生日等字段；如果不存在返回 None

        Raises:
            httpx.HTTPError: HTTP 请求失败
        """
        # 确保 HTTP 客户端已初始化（延迟创建）
        self._ensure_initialized()

        # 构建请求 URL（对齐 go_ai_talk 的 history-service 实际接口）
        # 使用 history-service 的 birthday 接口，deviceNo 以 query 参数传递
        url = f"{settings.history_service_url}/device/history/api/birthday"

        # 构建 query 参数（go 侧用 query 方式传 deviceNo）
        params = {"deviceNo": device_no}

        try:
            # 发起 GET 请求
            response = await self._client.get(url, params=params)

            # 检查响应状态码
            if response.status_code == 404:
                # 设备不存在或没有宝宝信息，返回 None
                logger.warning(f"宝宝画像不存在: device_no={device_no}")
                return None

            response.raise_for_status()

            # 返回 GoFrame 包装内的 data 业务对象（含 babyName/birthday/sex 等）
            payload = self._unwrap_go_data(response.json())
            if isinstance(payload, dict):
                return payload
            logger.warning(f"宝宝画像 data 载荷格式异常: device_no={device_no}")
            return None

        except httpx.HTTPError as e:
            # 记录错误日志
            logger.error(f"获取宝宝画像失败: device_no={device_no}, error={str(e)}")
            raise

    async def close(self):
        """
        关闭 HTTP 客户端

        业务逻辑：
        关闭 httpx 客户端连接，释放资源。
        如果客户端未初始化则不执行任何操作。
        """
        if self._initialized:
            await self._client.aclose()


# 创建全局 HTTP 客户端实例
http_client = HttpClient()
