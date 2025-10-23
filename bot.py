#!/usr/bin/env python3
"""
Telegram Calendar Bot
A bot that helps you create Google Calendar events through Telegram.
"""

import os
import logging
from datetime import datetime, timedelta
from typing import Dict, Any
import pytz

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from calendar_picker import create_calendar_keyboard, process_calendar_selection

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Conversation states
WAITING_FOR_NAME, WAITING_FOR_DATE, WAITING_FOR_TIME, CONFIRM_CONFLICT = range(4)

# Google Calendar API scopes
SCOPES = ['https://www.googleapis.com/auth/calendar']

# Default event settings
DEFAULT_EVENT_TIME = "15:00"  # 3:00 PM
DEFAULT_EVENT_DURATION_MINUTES = 30
DEFAULT_REMINDER_MINUTES = 10


class CalendarBot:
    """Main bot class handling all interactions."""
    
    def __init__(self):
        self.calendar_service = None
        self.user_timezones: Dict[int, str] = {}  # user_id -> timezone
        
    def get_calendar_service(self):
        """Get or create Google Calendar service."""
        if self.calendar_service:
            return self.calendar_service
            
        creds = None
        # Token file stores the user's access and refresh tokens
        if os.path.exists('token.json'):
            creds = Credentials.from_authorized_user_file('token.json', SCOPES)
        
        # If there are no (valid) credentials available, let the user log in
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not os.path.exists('credentials.json'):
                    raise FileNotFoundError(
                        "credentials.json not found. Please follow the setup instructions."
                    )
                flow = InstalledAppFlow.from_client_secrets_file(
                    'credentials.json', SCOPES
                )
                creds = flow.run_local_server(port=0)
            
            # Save the credentials for the next run
            with open('token.json', 'w') as token:
                token.write(creds.to_json())
        
        self.calendar_service = build('calendar', 'v3', credentials=creds)
        return self.calendar_service
    
    def get_user_timezone(self, user_id: int) -> str:
        """Get user's timezone, default to UTC."""
        return self.user_timezones.get(user_id, 'UTC')
    
    def set_user_timezone(self, user_id: int, timezone: str):
        """Set user's timezone."""
        self.user_timezones[user_id] = timezone
    
    def check_conflicts(self, start_time: datetime, end_time: datetime) -> list:
        """Check for calendar conflicts in the given time range."""
        try:
            service = self.get_calendar_service()
            
            body = {
                "timeMin": start_time.isoformat(),
                "timeMax": end_time.isoformat(),
                "items": [{"id": "primary"}]
            }
            
            freebusy_result = service.freebusy().query(body=body).execute()
            busy_periods = freebusy_result['calendars']['primary'].get('busy', [])
            
            return busy_periods
        except HttpError as error:
            logger.error(f"Error checking conflicts: {error}")
            return []
    
    def create_event(
        self,
        summary: str,
        description: str,
        start_time: datetime,
        duration_minutes: int = DEFAULT_EVENT_DURATION_MINUTES
    ) -> Dict[str, Any]:
        """Create a calendar event."""
        try:
            service = self.get_calendar_service()
            
            end_time = start_time + timedelta(minutes=duration_minutes)
            
            event = {
                'summary': summary,
                'description': description,
                'start': {
                    'dateTime': start_time.isoformat(),
                    'timeZone': str(start_time.tzinfo),
                },
                'end': {
                    'dateTime': end_time.isoformat(),
                    'timeZone': str(end_time.tzinfo),
                },
                'reminders': {
                    'useDefault': False,
                    'overrides': [
                        {'method': 'popup', 'minutes': DEFAULT_REMINDER_MINUTES},
                    ],
                },
            }
            
            created_event = service.events().insert(
                calendarId='primary',
                body=event
            ).execute()
            
            return created_event
        except HttpError as error:
            logger.error(f"Error creating event: {error}")
            raise


# Initialize bot instance
bot_instance = CalendarBot()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a message when the command /start is issued."""
    user = update.effective_user
    await update.message.reply_text(
        f"Hi {user.first_name}! 👋\n\n"
        "I'll help you create Google Calendar events quickly.\n\n"
        "Just send me a message with the event details (text or link), "
        "and I'll guide you through creating the event.\n\n"
        "Commands:\n"
        "/settimezone - Set your current timezone\n"
        "/help - Show this help message"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a message when the command /help is issued."""
    await update.message.reply_text(
        "📅 *Telegram Calendar Bot Help*\n\n"
        "*How to create an event:*\n"
        "1. Send me a message with event details (this becomes the description)\n"
        "2. I'll ask you for the event name\n"
        "3. Select a date from the calendar\n"
        "4. Confirm or change the time (default: 3:00 PM)\n"
        "5. Done! Event created in your Google Calendar\n\n"
        "*Commands:*\n"
        "/start - Start the bot\n"
        "/settimezone - Set your current timezone\n"
        "/help - Show this help message\n\n"
        "*Features:*\n"
        "• Conflict detection\n"
        "• Timezone support\n"
        "• 10-minute reminder before events\n"
        "• 30-minute default duration",
        parse_mode='Markdown'
    )


async def set_timezone_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /settimezone command."""
    await update.message.reply_text(
        "Please send me your timezone in IANA format.\n\n"
        "Examples:\n"
        "• America/New_York\n"
        "• Europe/London\n"
        "• Asia/Tokyo\n"
        "• America/Los_Angeles\n\n"
        "You can find your timezone at: https://en.wikipedia.org/wiki/List_of_tz_database_time_zones"
    )


async def receive_timezone(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Receive and validate timezone."""
    timezone_str = update.message.text.strip()
    
    try:
        # Validate timezone
        pytz.timezone(timezone_str)
        
        # Store timezone
        user_id = update.effective_user.id
        bot_instance.set_user_timezone(user_id, timezone_str)
        
        await update.message.reply_text(
            f"✅ Timezone set to: {timezone_str}\n\n"
            "All your events will now be created in this timezone."
        )
    except pytz.exceptions.UnknownTimeZoneError:
        await update.message.reply_text(
            f"❌ Invalid timezone: {timezone_str}\n\n"
            "Please use a valid IANA timezone format.\n"
            "Examples: America/New_York, Europe/London, Asia/Tokyo"
        )


async def start_event_creation(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Start the event creation process."""
    message = update.message.text
    
    # Check if message is valid
    if not message or len(message.strip()) == 0:
        await update.message.reply_text(
            "Hey, I can't make an event out of that. Send me either text or a link."
        )
        return ConversationHandler.END
    
    # Store the description
    context.user_data['description'] = message
    
    await update.message.reply_text(
        "Got it! 📝\n\nWhat would you like to name this event?"
    )
    
    return WAITING_FOR_NAME


async def receive_event_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Receive the event name and show calendar."""
    event_name = update.message.text
    
    if not event_name or len(event_name.strip()) == 0:
        await update.message.reply_text(
            "Hey, I can't make an event out of that. Send me either text or a link."
        )
        return ConversationHandler.END
    
    # Store the event name
    context.user_data['event_name'] = event_name
    
    # Show calendar
    keyboard = create_calendar_keyboard()
    await update.message.reply_text(
        "📅 Please select a date:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    
    return WAITING_FOR_DATE


async def receive_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle calendar date selection."""
    query = update.callback_query
    await query.answer()
    
    result = process_calendar_selection(query.data)
    
    if result['action'] == 'navigate':
        # Update calendar to new month
        keyboard = create_calendar_keyboard(result['year'], result['month'])
        await query.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup(keyboard))
        return WAITING_FOR_DATE
    
    elif result['action'] == 'selected':
        # Date selected
        selected_date = result['date']
        context.user_data['selected_date'] = selected_date
        
        # Get user's timezone
        user_id = update.effective_user.id
        timezone_str = bot_instance.get_user_timezone(user_id)
        
        # Format date for display
        date_str = selected_date.strftime("%A, %B %d, %Y")
        
        # Create confirmation keyboard
        keyboard = [
            [
                InlineKeyboardButton("✅ Yes, create it", callback_data='confirm_time'),
                InlineKeyboardButton("⏰ Change Time", callback_data='change_time')
            ]
        ]
        
        await query.edit_message_text(
            f"Event will be set for:\n"
            f"📅 {date_str}\n"
            f"⏰ {DEFAULT_EVENT_TIME}\n"
            f"🌍 Timezone: {timezone_str}\n\n"
            f"Is this correct?",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        
        return WAITING_FOR_TIME


async def handle_time_confirmation(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle time confirmation or change."""
    query = update.callback_query
    await query.answer()
    
    if query.data == 'change_time':
        await query.edit_message_text(
            "⏰ Please enter the time in HH:MM format (24-hour).\n\n"
            "Examples:\n"
            "• 09:00 (9:00 AM)\n"
            "• 14:30 (2:30 PM)\n"
            "• 18:45 (6:45 PM)"
        )
        return WAITING_FOR_TIME
    
    elif query.data == 'confirm_time':
        # Use default time
        context.user_data['event_time'] = DEFAULT_EVENT_TIME
        return await create_calendar_event(update, context)


async def receive_custom_time(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Receive custom time from user."""
    time_str = update.message.text.strip()
    
    try:
        # Validate time format
        datetime.strptime(time_str, "%H:%M")
        context.user_data['event_time'] = time_str
        
        return await create_calendar_event(update, context)
    except ValueError:
        await update.message.reply_text(
            "❌ Invalid time format. Please use HH:MM (24-hour format).\n\n"
            "Examples: 09:00, 14:30, 18:45"
        )
        return WAITING_FOR_TIME


async def create_calendar_event(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Create the calendar event."""
    # Get stored data
    event_name = context.user_data['event_name']
    description = context.user_data['description']
    selected_date = context.user_data['selected_date']
    event_time = context.user_data.get('event_time', DEFAULT_EVENT_TIME)
    
    # Get user's timezone
    user_id = update.effective_user.id
    timezone_str = bot_instance.get_user_timezone(user_id)
    tz = pytz.timezone(timezone_str)
    
    # Combine date and time
    time_parts = event_time.split(':')
    start_time = tz.localize(datetime(
        selected_date.year,
        selected_date.month,
        selected_date.day,
        int(time_parts[0]),
        int(time_parts[1])
    ))
    
    end_time = start_time + timedelta(minutes=DEFAULT_EVENT_DURATION_MINUTES)
    
    # Check for conflicts
    conflicts = bot_instance.check_conflicts(start_time, end_time)
    
    if conflicts:
        # Store event data for later
        context.user_data['start_time'] = start_time
        context.user_data['end_time'] = end_time
        
        keyboard = [
            [
                InlineKeyboardButton("✅ Yes, create anyway", callback_data='create_anyway'),
                InlineKeyboardButton("❌ No, cancel", callback_data='cancel_event')
            ]
        ]
        
        message = (
            f"⚠️ *Conflict detected!*\n\n"
            f"You have {len(conflicts)} existing event(s) at that time:\n"
        )
        
        for conflict in conflicts:
            conflict_start = conflict['start']
            conflict_end = conflict['end']
            message += f"• {conflict_start} to {conflict_end}\n"
        
        message += "\nWould you like to create the event anyway?"
        
        if update.callback_query:
            await update.callback_query.edit_message_text(
                message,
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode='Markdown'
            )
        else:
            await update.message.reply_text(
                message,
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode='Markdown'
            )
        
        return CONFIRM_CONFLICT
    
    # No conflicts, create event
    try:
        event = bot_instance.create_event(event_name, description, start_time)
        
        message = (
            f"✅ *Event created!*\n\n"
            f"📝 {event_name}\n"
            f"📅 {start_time.strftime('%A, %B %d, %Y')}\n"
            f"⏰ {start_time.strftime('%H:%M')} - {end_time.strftime('%H:%M')}\n"
            f"🌍 {timezone_str}\n\n"
            f"🔔 Reminder: 10 minutes before\n\n"
            f"[View in Google Calendar]({event['htmlLink']})"
        )
        
        if update.callback_query:
            await update.callback_query.edit_message_text(
                message,
                parse_mode='Markdown'
            )
        else:
            await update.message.reply_text(message, parse_mode='Markdown')
        
    except Exception as e:
        error_message = (
            f"❌ *Error creating event*\n\n"
            f"There was an error connecting to Google Calendar.\n"
            f"Error: {str(e)}\n\n"
            f"Please try again later."
        )
        
        if update.callback_query:
            await update.callback_query.edit_message_text(
                error_message,
                parse_mode='Markdown'
            )
        else:
            await update.message.reply_text(error_message, parse_mode='Markdown')
    
    return ConversationHandler.END


async def handle_conflict_response(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle user's response to conflict warning."""
    query = update.callback_query
    await query.answer()
    
    if query.data == 'cancel_event':
        await query.edit_message_text("❌ Event creation cancelled.")
        return ConversationHandler.END
    
    elif query.data == 'create_anyway':
        # Get stored data
        event_name = context.user_data['event_name']
        description = context.user_data['description']
        start_time = context.user_data['start_time']
        end_time = context.user_data['end_time']
        
        try:
            event = bot_instance.create_event(event_name, description, start_time)
            
            user_id = update.effective_user.id
            timezone_str = bot_instance.get_user_timezone(user_id)
            
            message = (
                f"✅ *Event created!*\n\n"
                f"📝 {event_name}\n"
                f"📅 {start_time.strftime('%A, %B %d, %Y')}\n"
                f"⏰ {start_time.strftime('%H:%M')} - {end_time.strftime('%H:%M')}\n"
                f"🌍 {timezone_str}\n\n"
                f"🔔 Reminder: 10 minutes before\n\n"
                f"[View in Google Calendar]({event['htmlLink']})"
            )
            
            await query.edit_message_text(message, parse_mode='Markdown')
            
        except Exception as e:
            error_message = (
                f"❌ *Error creating event*\n\n"
                f"There was an error connecting to Google Calendar.\n"
                f"Error: {str(e)}\n\n"
                f"Please try again later."
            )
            await query.edit_message_text(error_message, parse_mode='Markdown')
        
        return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancel the conversation."""
    await update.message.reply_text("❌ Event creation cancelled.")
    return ConversationHandler.END


def main() -> None:
    """Start the bot."""
    # Get bot token from environment variable
    token = os.environ.get('TELEGRAM_BOT_TOKEN')
    if not token:
        raise ValueError(
            "TELEGRAM_BOT_TOKEN environment variable not set. "
            "Please set it before running the bot."
        )
    
    # Create the Application
    application = Application.builder().token(token).build()
    
    # Add conversation handler
    conv_handler = ConversationHandler(
        entry_points=[
            MessageHandler(
                filters.TEXT & ~filters.COMMAND,
                start_event_creation
            )
        ],
        states={
            WAITING_FOR_NAME: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_event_name
                )
            ],
            WAITING_FOR_DATE: [
                CallbackQueryHandler(receive_date)
            ],
            WAITING_FOR_TIME: [
                CallbackQueryHandler(handle_time_confirmation),
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_custom_time
                )
            ],
            CONFIRM_CONFLICT: [
                CallbackQueryHandler(handle_conflict_response)
            ],
        },
        fallbacks=[CommandHandler('cancel', cancel)],
    )
    
    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("settimezone", set_timezone_command))
    application.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND & filters.Regex(r'^[A-Za-z]+/[A-Za-z_]+$'),
            receive_timezone
        )
    )
    application.add_handler(conv_handler)
    
    # Start the Bot
    logger.info("Starting bot...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()

