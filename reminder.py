import os
from datetime import datetime, timedelta
import gspread
from urllib.parse import quote
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail
from google.oauth2.service_account import Credentials
import email_config
from flask import request
from zoneinfo import ZoneInfo

SENDGRID_API_KEY = email_config.SENDGRID_API_KEY
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CREDENTIALS_PATH = os.path.join(BASE_DIR, "data", "google_credentials.json")

# 2. Explicitly pass the scopes here
creds = Credentials.from_service_account_file(
    CREDENTIALS_PATH, scopes=SCOPES
)
client = gspread.authorize(creds)

# Paste the long alphanumeric ID string from your Google Sheet URL link here:
SPREADSHEET_ID = "1WKc2PzunUqT7YNXXbtvhyHCMWIx3ijehTAu6_gmxf5c"

# Set BASE_URL in Render's Environment tab to https://<your-service>.onrender.com
ENV_BASE_URL = os.environ.get("BASE_URL", "").rstrip("/")
DEFAULT_LOCAL_URL = "http://127.0.0.1:5000"

def get_base_url():
    if ENV_BASE_URL:
        return ENV_BASE_URL
    try:
        host = request.host_url.rstrip("/")
        if host:
            return host
    except RuntimeError:
        # Outside a Flask request (e.g., reminder.py or broadcast.py)
        pass
    return DEFAULT_LOCAL_URL

CENTRAL_TZ = ZoneInfo("America/Chicago")

def now_central() -> datetime:
    return datetime.now(CENTRAL_TZ)

def timestamp_central() -> str:
    return now_central().strftime("%Y-%m-%d %H:%M:%S")

def send_one_week_reminders():
    # 1. Calculate the target date (Exactly 7 days from today)
    today_str = now_central().strftime("%Y-%m-%d")
    target_date = (now_central() + timedelta(days=7)).strftime("%Y-%m-%d")
    print(f"🔍 Scanning for events happening on: {target_date} (7 days out)")

    # 2. Grab all records from the RSVP sheet
    sheet = client.open_by_key(SPREADSHEET_ID).worksheet("RSVPs")
    all_rows = sheet.get_all_records()
    reminders_sent = 0

    # 3. Loop through rows and check dates
    for row in all_rows:
        event_date = str(row.get("Event Date", "")).strip()

        if event_date < today_str:
            continue

        if event_date == target_date:
            athlete_id = str(row.get("Athlete ID", "")).strip()
            athlete_name = str(row.get("Name", "")).strip()
            athlete_email = str(row.get("Email", "")).strip()
            event_title = str(row.get("Event Title", "")).strip()

            if not athlete_email:
                print(f"⚠️ Skipping {athlete_name} ({athlete_id}) - No email found.")
                continue

            # URL-encode the event title to safely include it in the query string
            encoded_id = quote(athlete_id)
            encoded_event = quote(event_title)
            encoded_date = quote(event_date)


            # Generate unique 1-click response URLs for this specific event and athlete
            yes_url = f"{get_base_url()}/response?id={encoded_id}&event={encoded_event}&date={encoded_date}&status=yes"
            no_url = f"{get_base_url()}/response?id={encoded_id}&event={encoded_event}&date={encoded_date}&status=no"

            # 2. Build the visual HTML block with your pastel light blue (#8ECAE6) button
            events_html_blocks = f"""
            <div style="margin-bottom: 20px; padding: 15px; border: 1px solid #e2e8f0; border-radius: 8px; background: #fdfdfd;">
                <p style="margin: 0 0 10px 0; font-size: 16px; font-weight: bold; color: #000000;">{event_title} ({event_date})</p>
                <div>
                    <a href="{yes_url}" style="background-color: #8ECAE6; color: #000000; padding: 8px 16px; text-decoration: none; border-radius: 5px; font-weight: 600; font-size: 13px; display: inline-block; margin-right: 10px;">I'm Going! 🎉</a>
                    <a href="{no_url}" style="background-color: #e2e8f0; color: #333333; padding: 8px 16px; text-decoration: none; border-radius: 5px; font-weight: 600; font-size: 13px; display: inline-block;">Can't Make It ❌</a>
                </div>
            </div>
            """

            # 3. Assemble the full email body containing all event blocks and send via SendGrid
            message_body_html = f"""
            <p style="font-size: 17px; line-height: 1.5; color: #000000;">Hey {athlete_name}! 👋</p>
            <p style="font-size: 17px; line-height: 1.5; color: #000000;">Just checking in on the upcoming show you saved a spot for! Let us know if you're still good to go:</p>

            {events_html_blocks}
            """

            # 6. Send via SendGrid
            message = Mail(
                from_email=email_config.SENDER_EMAIL,  # Update to your verified sender email
                to_emails=athlete_email,
                subject=f'Reminder: {event_title} in 1 Week!',
                html_content=message_body_html
            )

            try:
                sg = SendGridAPIClient(SENDGRID_API_KEY)
                sg.send(message)
                print(f"✅ Reminder sent to {athlete_name} for {event_title}")
                reminders_sent += 1
            except Exception as e:
                print(f"❌ Error sending email to {athlete_email}: {e}")

    print(f"🏁 Reminder run complete. Total emails sent: {reminders_sent}")

if __name__ == "__main__":
    send_one_week_reminders()