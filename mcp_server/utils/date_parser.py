"""
日期解析工具
"""
from typing import Dict, Any
from datetime import datetime, timedelta
class DateParser:
    """日期解析工具类"""
    @staticmethod
    def resolve_date_range_expression(expression: str) -> Dict[str, Any]:
        today = datetime.now().date()
        expr_lower = expression.lower().strip()
        if expr_lower in ["今天", "today", "今日"]:
            return {
                "success": True,
                "expression": expression,
                "date_range": {
                    "start": today.isoformat(),
                    "end": today.isoformat()
                },
                "current_date": today.isoformat(),
                "description": f"今天（{today.isoformat()}）"
            }
        if expr_lower in ["昨天", "yesterday", "昨日"]:
            yesterday = today - timedelta(days=1)
            return {
                "success": True,
                "expression": expression,
                "date_range": {
                    "start": yesterday.isoformat(),
                    "end": yesterday.isoformat()
                },
                "current_date": today.isoformat(),
                "description": f"昨天（{yesterday.isoformat()}）"
            }
        if expr_lower in ["本周", "this week", "这周"]:
            days_since_monday = today.weekday()
            monday = today - timedelta(days=days_since_monday)
            sunday = monday + timedelta(days=6)
            return {
                "success": True,
                "expression": expression,
                "date_range": {
                    "start": monday.isoformat(),
                    "end": sunday.isoformat()
                },
                "current_date": today.isoformat(),
                "description": f"本周（周一到周日，{monday.isoformat()} 至 {sunday.isoformat()}）"
            }
        if expr_lower in ["上周", "last week", "上星期"]:
            days_since_monday = today.weekday()
            this_monday = today - timedelta(days=days_since_monday)
            last_monday = this_monday - timedelta(days=7)
            last_sunday = last_monday + timedelta(days=6)
            return {
                "success": True,
                "expression": expression,
                "date_range": {
                    "start": last_monday.isoformat(),
                    "end": last_sunday.isoformat()
                },
                "current_date": today.isoformat(),
                "description": f"上周（周一到周日，{last_monday.isoformat()} 至 {last_sunday.isoformat()}）"
            }

        if expr_lower in ["本月", "this month", "这个月"]:
            first_day = today.replace(day=1)
            if today.month == 12:
                next_month_first = today.replace(year=today.year + 1, month=1, day=1)
            else:
                next_month_first = today.replace(month=today.month + 1, day=1)
            last_day = next_month_first - timedelta(days=1)
            return {
                "success": True,
                "expression": expression,
                "date_range": {
                    "start": first_day.isoformat(),
                    "end": last_day.isoformat()
                },
                "current_date": today.isoformat(),
                "description": f"本月（{first_day.isoformat()} 至 {last_day.isoformat()}）"
            }
        if expr_lower in ["上月", "last month", "上个月"]:
            if today.month == 1:
                last_month_first = today.replace(year=today.year - 1, month=12, day=1)
            else:
                last_month_first = today.replace(month=today.month - 1, day=1)
            this_month_first = today.replace(day=1)
            last_month_last = this_month_first - timedelta(days=1)
            return {
                "success": True,
                "expression": expression,
                "date_range": {
                    "start": last_month_first.isoformat(),
                    "end": last_month_last.isoformat()
                },
                "current_date": today.isoformat(),
                "description": f"上月（{last_month_first.isoformat()} 至 {last_month_last.isoformat()}）"
            }
        import re
        match = re.search(r'最近(\d+)天|last\s*(\d+)\s*days?', expr_lower)
        if match:
            days = int(match.group(1) or match.group(2))
            start_date = today - timedelta(days=days - 1)  # 包含今天
            return {
                "success": True,
                "expression": expression,
                "date_range": {
                    "start": start_date.isoformat(),
                    "end": today.isoformat()
                },
                "current_date": today.isoformat(),
                "description": f"最近{days}天（{start_date.isoformat()} 至 {today.isoformat()}）"
            }

        return {
            "success": True,
            "expression": expression,
            "date_range": {
                "start": today.isoformat(),
                "end": today.isoformat()
            },
            "current_date": today.isoformat(),
            "description": f"解析表达式: {expression}（默认返回今天）"
        }