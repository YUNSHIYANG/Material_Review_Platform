"""用户批量导入/导出（Excel，openpyxl）。"""
import io
import json
from datetime import timedelta

from openpyxl import Workbook, load_workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

# 模板表头（顺序即列顺序）
HEADERS = [
    "用户名",
    "角色",
    "姓名/团队名称",
    "学工号",
    "邮箱",
    "初始密码（留空自动生成）",
    "成员姓名(JSON数组)",
    "成员学工号(JSON数组)",
]

ROLE_ALIAS = {
    "team": "team",
    "提交人": "team",
    "提交人（团队）": "team",
    "staff": "staff",
    "审核员": "staff",
    "admin": "admin",
    "管理员": "admin",
    "super_admin": "super_admin",
    "超管": "super_admin",
    "超级管理员": "super_admin",
}

STATUS_LABELS = {
    "pending": "待分配", "first_reviewing": "初审中", "admin_reviewing": "再审中",
    "pending_admin_intervention": "待超管介入", "passed": "已通过", "rejected": "未通过",
    "returned": "已打回", "withdrawn": "已撤回",
}
PROGRESS_HEADERS = ["提交状态", "最新工单ID", "提交序号", "最新提交时间（北京时间）"]

EXPORT_HEADERS = [
    "用户名", "角色", "姓名/团队名称", "学工号", "邮箱", "密码",
    "成员姓名", "成员学工号", "当前待办数", "累计完成数", "是否锁定",
    *PROGRESS_HEADERS, "最新附件名", "用户ID", "超时权重", "强制惩罚因子", "登录失败次数", "锁定至（北京时间）",
]


def _to_bool_locked(locked_until) -> str:
    return "是" if locked_until else "否"


def _export_password(u) -> str:
    """仅导出系统设置的初始/重置密码（用户尚未自行修改过，password_changed_at 为空）。

    用户一旦自行修改密码（password_changed_at 非空），明文不再暴露，一律屏蔽，
    规避"导出账密"导致已修改密码泄露的风险。
    """
    if u.password_changed_at is None:
        return u.plain_password or ""
    return "已修改（不显示）"


def build_template() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "用户数据"
    ws.append(HEADERS)
    ws.append([
        "team_example", "team", "示例团队", "", "team@example.com", "",
        '["张三","李四"]', '["2024001","2024002"]',
    ])
    # 角色下拉
    dv = DataValidation(
        type="list",
        formula1='"team,staff,admin,super_admin"',
        allow_blank=False,
        showErrorMessage=True,
        errorTitle="角色取值错误",
        error="角色只能填：team / staff / admin / super_admin",
    )
    ws.add_data_validation(dv)
    dv.add(f"B2:B1001")

    # 表头样式
    head_fill = PatternFill("solid", fgColor="4472C4")
    head_font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = head_fill
        cell.font = head_font
        cell.alignment = Alignment(vertical="center")
    for col, width in zip(HEADERS, (18, 14, 16, 12, 24, 22, 30, 30)):
        ws.column_dimensions[get_column_letter(HEADERS.index(col) + 1)].width = width
    ws.freeze_panes = "A2"

    sheet = wb.create_sheet("填写说明")
    tips = [
        "一、每行一个用户，请勿修改第一行表头。",
        "二、角色取值：team（提交人/团队）、staff（审核员）、admin（管理员）、super_admin（超级管理员）。",
        "三、审核员/管理员必须填写真实姓名与学工号，且学工号不可与其他审核员/管理员重复。",
        "四、提交人（team）必须填写成员姓名与成员学工号，两组JSON数组一一对应，且各不超过12人。",
        "五、初始密码留空则由系统自动生成8位临时密码（含大小写字母+数字+特殊字符），用户首次登录将强制改密。",
        "六、成员姓名示例：[\"张三\",\"李四\"]；也可用中文顿号分隔：张三、李四。",
        "七、导入前请删除示例行。",
    ]
    for t in tips:
        sheet.append([t])
    sheet.column_dimensions["A"].width = 90

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _parse_cell(value):
    if value is None:
        return ""
    return str(value).strip()


def _parse_json_or_split(text: str) -> list[str]:
    text = (text or "").strip()
    if not text:
        return []
    if text.startswith("["):
        try:
            v = json.loads(text)
            if isinstance(v, list):
                return [str(x).strip() for x in v if str(x).strip()]
        except (json.JSONDecodeError, TypeError):
            pass
    parts = [p.strip() for p in text.replace("，", "、").replace(",", "、").split("、") if p.strip()]
    return parts


def parse_import_rows(content: bytes) -> list[dict]:
    """解析上传的 Excel：返回 [{row, username, data(原始字典)}, ...]，跳过全空行。"""
    wb = load_workbook(io.BytesIO(content), data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    header = [str(h).strip() if h is not None else "" for h in rows[0]]
    result = []
    for idx, values in enumerate(rows[1:], start=2):
        if values is None or all(v is None or str(v).strip() == "" for v in values):
            continue
        record = {"row": idx}
        for pos, key in enumerate(HEADERS):
            record[key] = _parse_cell(values[pos]) if pos < len(values) else ""
        result.append(record)
    return result


def _beijing_time(value):
    # 数据库使用无时区 UTC，Excel 的日期单元格也不能携带时区。
    return (value + timedelta(hours=8)).replace(microsecond=0) if value else None


def _append_row(sheet, values):
    cells = []
    # 用户输入（包括以等号开头的团队名、密码和附件名）始终作为文本写入。
    for value in values:
        cell = WriteOnlyCell(sheet, value=value)
        if isinstance(cell.value, str):
            cell.data_type = "s"
            cell.alignment = Alignment(wrap_text=True, vertical="center")
        elif cell.is_date:
            cell.number_format = "yyyy-mm-dd hh:mm:ss"
        cells.append(cell)
    sheet.append(cells)


def _format_sheet(sheet, widths):
    fill = PatternFill("solid", fgColor="23558C")
    font = Font(color="FFFFFF", bold=True)
    for i, (cell, width) in enumerate(zip(sheet[1], widths), start=1):
        cell.fill = fill
        cell.font = font
        sheet.column_dimensions[get_column_letter(i)].width = width
    sheet.freeze_panes = "B2"
    sheet.auto_filter.ref = sheet.dimensions


def export_users(rows, *, progress_only=False) -> bytes:
    """每个未删除团队只占一行，单独导出进度时不生成账号工作表。"""
    wb = Workbook()
    if progress_only:
        progress = wb.active
    else:
        users = wb.active
        users.title = "全部用户信息"
        users.append(EXPORT_HEADERS)
        progress = wb.create_sheet()
    progress.title = "团队提交进度"
    progress.append(["团队名称", *PROGRESS_HEADERS])
    for user, latest in rows:
        state = [None] * len(PROGRESS_HEADERS)
        if user.role == "team":
            if latest:
                state = [
                    STATUS_LABELS.get(latest.status, latest.status),
                    latest.id, latest.submit_round, _beijing_time(latest.created_at),
                ]
            else:
                state[0] = "未提交"
            _append_row(progress, [user.real_name, *state])
        if not progress_only:
            _append_row(users, [
                user.username, user.role, user.real_name, user.student_id, user.email,
                _export_password(user),
                json.dumps(user.member_names_raw or user.member_names or [], ensure_ascii=False),
                json.dumps(user.member_student_ids or [], ensure_ascii=False),
                user.current_pending_count, user.total_completed_count, _to_bool_locked(user.locked_until),
                *state, latest.file_stored_name if latest else None, user.id,
                user.timeout_count, user.system_forced_penalty, user.login_fail_count,
                _beijing_time(user.locked_until),
            ])

    if not progress_only:
        _format_sheet(users, (18, 15, 38, 16, 28, 24, 32, 36, 15, 15, 13, 18, 16, 13, 30, 36, 12, 14, 18, 18, 28))
    _format_sheet(progress, (44, 18, 16, 13, 30))
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
