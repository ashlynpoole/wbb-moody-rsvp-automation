import os
import gspread
from google.oauth2.service_account import Credentials
import os
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail
import os
from app import get_base_url
import email_config
from flask import request

# Configuration Setup
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CREDENTIALS_PATH = os.path.join(BASE_DIR, "data", "google_credentials.json")
SCOPES = [
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/drive'
]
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

def send_monthly_rsvp_links():
    print("🚀 Initializing monthly RSVP broadcast!")
    try:
        # 2. Connect to Google Sheets and grab the active roster
        creds = Credentials.from_service_account_file(CREDENTIALS_PATH, scopes=SCOPES)
        client = gspread.authorize(creds)
        sheet = client.open_by_key(SPREADSHEET_ID).worksheet("Roster")
        athletes = sheet.get_all_records() 
    except Exception as e:
        print(f"❌ Error accessing Google Sheet: {e}")
        return

    if not athletes:
        print("⚠️ Broadcast cancelled: Roster is empty.")
        return

    print(f"📋 Found {len(athletes)} athletes. Generating custom links...\n")

    # 3. Loop through every row in your spreadsheet roster
    for row in athletes:
        athlete_id = str(row.get("Athlete ID") or "").strip().lower()
        athlete_name = row.get("Name")
        
        if not athlete_id or not athlete_name:
            continue
            
        # 4. Generate the exact custom URL that app.py is waiting for!
        personal_url = f"{get_base_url()}/rsvp/{athlete_id}"
        
        # 5. Formulate the text notification copy
        message_body_html = f"""
            <p style="font-size: 17px; line-height: 1.5; color: #000000; margin-bottom: 8px;">
                Hey {athlete_name}!
            </p>
            <p style="font-size: 17px; line-height: 1.5; color: #000000; margin-top: 0;">
                We’ve got some awesome Moody Center shows coming up this month! Check out the lineup and claim your spot for the concerts you want to go to:
            </p>

            <div style="margin: 18px 0;">
                <a href="{personal_url}" style="background-color: #8ECAE6; color: #023047; padding: 10px 18px; text-decoration: none; border-radius: 6px; font-weight: 600; font-size: 14px; display: inline-block;">Pick Your Concerts 🎉</a>
            </div>
        """
        print(f"👉 Prepared notification for {athlete_name} ({athlete_id})")
        
        # --- SENDGRID DISPATCHER ---
        # Make sure your Google Sheet includes an 'Email' column!
        athlete_email = row.get("Email")
        if not athlete_email:
            print(f"⚠️ No email found for {athlete_name} ({athlete_id}). Skipping.")
            continue
        recipient_email = athlete_email  

        message = Mail(
            from_email=email_config.SENDER_EMAIL,  # Must be verified in SendGrid
            to_emails=recipient_email,
            subject='🗓️ Upcoming Moody Center Events - RSVP',
            html_content=message_body_html
        )

        try:
            # Pulls your API key securely from your environment variables
            sg = SendGridAPIClient(email_config.SENDGRID_API_KEY)
            response = sg.send(message)
            
            print(f"✅ Successfully sent email to {athlete_name}! (Status: {response.status_code})")
        except Exception as e:
            print(f"❌ Failed to send email to {athlete_name}: {e}")

    print("🏁 BROADCAST COMPLETED")
            

if __name__ == "__main__":
    send_monthly_rsvp_links()
