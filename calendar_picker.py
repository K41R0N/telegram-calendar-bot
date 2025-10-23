"""
Calendar picker for Telegram inline keyboard.
Creates a month-view calendar that users can navigate and select dates from.
"""

from datetime import datetime, date
from calendar import monthrange
from telegram import InlineKeyboardButton


def create_calendar_keyboard(year: int = None, month: int = None) -> list:
    """
    Create an inline keyboard with a calendar for the given month.
    
    Args:
        year: Year to display (default: current year)
        month: Month to display (default: current month)
    
    Returns:
        List of button rows for InlineKeyboardMarkup
    """
    now = datetime.now()
    if year is None:
        year = now.year
    if month is None:
        month = now.month
    
    # Month and year header
    month_names = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December"
    ]
    
    keyboard = []
    
    # Header row with month and year
    header_row = [
        InlineKeyboardButton(
            f"📅 {month_names[month-1]} {year}",
            callback_data="ignore"
        )
    ]
    keyboard.append(header_row)
    
    # Navigation row
    prev_month = month - 1 if month > 1 else 12
    prev_year = year if month > 1 else year - 1
    next_month = month + 1 if month < 12 else 1
    next_year = year if month < 12 else year + 1
    
    nav_row = [
        InlineKeyboardButton(
            "◀️",
            callback_data=f"cal_nav_{prev_year}_{prev_month}"
        ),
        InlineKeyboardButton(
            "Today",
            callback_data=f"cal_today"
        ),
        InlineKeyboardButton(
            "▶️",
            callback_data=f"cal_nav_{next_year}_{next_month}"
        )
    ]
    keyboard.append(nav_row)
    
    # Day of week headers
    day_headers = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
    day_header_row = [
        InlineKeyboardButton(day, callback_data="ignore")
        for day in day_headers
    ]
    keyboard.append(day_header_row)
    
    # Get first day of month and number of days
    first_weekday, num_days = monthrange(year, month)
    # monthrange returns 0=Monday, but we want 0=Monday too, so it's correct
    
    # Create calendar grid
    current_day = 1
    week_row = []
    
    # Fill in empty cells before first day
    for _ in range(first_weekday):
        week_row.append(InlineKeyboardButton(" ", callback_data="ignore"))
    
    # Fill in the days
    while current_day <= num_days:
        # Check if this day is in the past
        current_date = date(year, month, current_day)
        is_past = current_date < now.date()
        
        if is_past:
            # Past dates are disabled
            button = InlineKeyboardButton(
                str(current_day),
                callback_data="ignore"
            )
        else:
            # Future dates are selectable
            button = InlineKeyboardButton(
                str(current_day),
                callback_data=f"cal_select_{year}_{month}_{current_day}"
            )
        
        week_row.append(button)
        
        # If week is complete, add to keyboard and start new week
        if len(week_row) == 7:
            keyboard.append(week_row)
            week_row = []
        
        current_day += 1
    
    # Fill in remaining empty cells
    while len(week_row) < 7 and len(week_row) > 0:
        week_row.append(InlineKeyboardButton(" ", callback_data="ignore"))
    
    if week_row:
        keyboard.append(week_row)
    
    return keyboard


def process_calendar_selection(callback_data: str) -> dict:
    """
    Process calendar callback data and return action.
    
    Args:
        callback_data: Callback data from button press
    
    Returns:
        Dictionary with action type and relevant data
    """
    if callback_data == "ignore":
        return {"action": "ignore"}
    
    if callback_data == "cal_today":
        now = datetime.now()
        return {
            "action": "navigate",
            "year": now.year,
            "month": now.month
        }
    
    if callback_data.startswith("cal_nav_"):
        # Navigation to different month
        parts = callback_data.split("_")
        year = int(parts[2])
        month = int(parts[3])
        return {
            "action": "navigate",
            "year": year,
            "month": month
        }
    
    if callback_data.startswith("cal_select_"):
        # Date selected
        parts = callback_data.split("_")
        year = int(parts[2])
        month = int(parts[3])
        day = int(parts[4])
        selected_date = date(year, month, day)
        return {
            "action": "selected",
            "date": selected_date
        }
    
    return {"action": "unknown"}

