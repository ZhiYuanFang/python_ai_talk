"""
prediction 内部训练 / 推理 / 只读状态 / 送达路由

业务说明：
供 Go 调用。须内部密钥。infer/train/status/deliver 不写 Redis。
deliver 学习推理后只返回 JSON。status 不训练、不推理、不写模型。
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from prediction.auth import require_internal_secret
from prediction.deliver import deliver_device
from prediction.service import infer_device, model_status, train_device

router = APIRouter(prefix="/internal", tags=["内部训推"])


class DeviceBody(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    device_no: str = Field(
        ...,
        validation_alias=AliasChoices("deviceNo", "device_no"),
        description="宝宝设备号",
    )


class DeliverBody(DeviceBody):
    created_non_appointment: Optional[bool] = Field(
        default=False,
        validation_alias=AliasChoices(
            "createdNonAppointment",
            "created_non_appointment",
            "newNonAppointment",
        ),
    )
    mutation: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("mutation", "historyMutation"),
    )
    wx_id: Optional[int] = Field(
        default=0,
        validation_alias=AliasChoices("wxId", "wx_id"),
    )
    history_id: Optional[int] = Field(
        default=0,
        validation_alias=AliasChoices("historyId", "history_id", "id"),
    )
    event_id: Optional[int] = Field(
        default=0,
        validation_alias=AliasChoices("eventId", "event_id"),
    )
    event_number: Optional[float] = Field(
        default=0,
        validation_alias=AliasChoices("eventNumber", "event_number"),
    )
    start_time: Optional[int] = Field(
        default=0,
        validation_alias=AliasChoices("startTime", "start_time"),
    )
    end_time: Optional[int] = Field(
        default=0,
        validation_alias=AliasChoices("endTime", "end_time"),
    )


class InferBody(DeviceBody):
    created_non_appointment: Optional[bool] = Field(
        default=False,
        validation_alias=AliasChoices(
            "createdNonAppointment",
            "created_non_appointment",
            "newNonAppointment",
        ),
        description="兼容旧字段：本次是否新建了一条非预约记录",
    )
    mutation: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("mutation", "historyMutation"),
        description="create/update/delete=CUD 只推理；rebuild=刷新重训；none=只读推理",
    )


@router.get("/status", summary="只读查询宝宝模型运维状态")
def internal_status(
    request: Request,
    deviceNo: str = Query("", description="宝宝设备号"),
    _: None = Depends(require_internal_secret),
):
    dn = str(deviceNo or request.query_params.get("device_no") or "").strip()
    try:
        return model_status(dn)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"状态查询失败: {exc}") from exc


@router.post("/train", summary="按宝宝首训/训练")
def internal_train(body: DeviceBody, _: None = Depends(require_internal_secret)):
    try:
        return train_device(body.device_no)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"训练失败: {exc}") from exc


@router.post("/infer", summary="按宝宝推理下次时刻")
def internal_infer(body: InferBody, _: None = Depends(require_internal_secret)):
    try:
        mut = str(body.mutation or "").strip().lower() or None
        if mut is not None and mut not in ("create", "update", "delete", "rebuild", "none"):
            raise HTTPException(
                status_code=400,
                detail="mutation 须为 create、update、delete、rebuild 或 none",
            )
        return infer_device(
            body.device_no,
            created_non_appointment=bool(body.created_non_appointment),
            mutation=mut,
        )
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"推理失败: {exc}") from exc


@router.post("/deliver", summary="学习推理并返回预测 JSON")
def internal_deliver(body: DeliverBody, _: None = Depends(require_internal_secret)):
    try:
        return deliver_device(
            body.device_no,
            mutation=str(body.mutation or ""),
            created_non_appointment=bool(body.created_non_appointment),
            wx_id=int(body.wx_id or 0),
            history_id=int(body.history_id or 0),
            event_id=int(body.event_id or 0),
            event_number=float(body.event_number or 0),
            start_time=int(body.start_time or 0),
            end_time=int(body.end_time or 0),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"送达失败: {exc}") from exc
