"""Separate calendar state from what we can responsibly say about registration."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

BEIJING = ZoneInfo("Asia/Shanghai")


def moment(value):
    dt = datetime.fromisoformat(value)
    return dt.astimezone(BEIJING) if dt.tzinfo else dt.replace(tzinfo=BEIJING)


def state(n, at):
    start, end = n.get("start"), n.get("end")
    closed = n.get("closed", "")
    if closed != "" and type(closed) is not bool:
        return "待确认"
    if closed is True or (end and (end < at[:10] if len(end) == 10 else end <= at)):
        return "已结束"
    if start and start > at:
        return "未开始"
    if not start or not end:
        return "待确认"
    return "报名中"


def material_state(value, at):
    if not value:
        return "未收录"
    if value == at[:10]:
        return "今日截止，具体时刻见原公告"
    if value < at[:10] or (len(value) > 10 and value <= at):
        return "已截止"
    return "未到截止日" if len(value) == 10 else "未到截止时间"


def assess(n, clock):
    at = clock.strftime("%Y-%m-%dT%H:%M")
    status = state(n, at)
    if n.get("conflict"):
        return "时间冲突", "conflict", "同一活动的已审公告存在差异，尚未确认哪一份生效。"
    if n.get("pending_update"):
        return "待复核", "pending_update", "学院原文有变化，本站正在核对。下方保留上次核对记录。"
    if n.get("attachment_pending"):
        return "待复核", "attachment_pending", "附件内容尚待核实，请查看学院原文。"
    if status != "报名中":
        return status, "", ""
    if n["end"] == at[:10]:
        return "今日截止，具体时刻见原公告", "date_only", "仅有截止日期，无法确认此刻能否提交。"
    if n["start"] == at[:10]:
        return "今日开始，具体时刻见原公告", "date_only", "仅有开始日期，无法确认此刻是否开放。"
    if n.get("source_failed") or not n.get("source_last"):
        return "待确认", "source_failed", "来源栏目未能核实，请以学院官网为准。"
    try:
        since_scan = clock - moment(n["source_last"])
        since_check = clock - moment(n.get("checked_at") or n["checked"])
        near = moment(n["end"]) - clock <= timedelta(hours=48)
    except (ValueError, TypeError, KeyError):
        return "待确认", "unknown_time", "缺少有效核对时间，请查看官网。"
    if not timedelta() <= since_scan <= timedelta(hours=36):
        return "待确认", "source_stale", "栏目超过 36 小时未成功检查或检查时间异常。"
    if not timedelta() <= since_check <= timedelta(hours=24 if near else 168):
        return (
            "待确认",
            "review_stale",
            "临近截止，需在最近 24 小时内重新核对。" if near else "人工核对已超过 7 天或核对时间异常。",
        )
    return status, "", ""
