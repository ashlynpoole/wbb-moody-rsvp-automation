from datetime import datetime
import os
from flask import Flask, render_template, jsonify, request
import gspread
from google.oauth2.service_account import Credentials
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail
from zoneinfo import ZoneInfo

# Import our secure credentials layout file
import email_config

# Import the function to load all events from Google Sheets
from events_sheets import load_all_events

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SPREADSHEET_ID = "1WKc2PzunUqT7YNXXbtvhyHCMWIx3ijehTAu6_gmxf5c"

def get_google_creds(scopes):
    for candidate in (
        os.path.join(BASE_DIR, "data", "google_credentials.json"),
        os.path.join(BASE_DIR, "google_credentials.json"),
    ):
        if os.path.exists(candidate):
            return Credentials.from_service_account_file(candidate, scopes=scopes)

    raise FileNotFoundError("Google credentials file not found in data/ or project root.")

# Explicitly pass the scopes here
creds = get_google_creds(SCOPES)
client = gspread.authorize(creds)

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

def fetch_live_athlete_info(target_id):
    """Connects to Google Sheets and looks up the athlete's name by their ID."""
    try:
        # Open your spreadsheet and target the Roster tab
        sheet = client.open_by_key(SPREADSHEET_ID).worksheet("Roster")
        records = sheet.get_all_records()
        
        # Loop through rows to see if any Athlete ID matches our URL parameter
        for row in records:
            athlete_id = str(row.get("Athlete ID")).strip().lower()
            if athlete_id == target_id.strip().lower():
                return row.get("Name", ""), row.get("Email", "") or "" # Found a match, return the name and email strings!
        return None, None # No matching ID found in your spreadsheet rows
    except Exception as e:
        print(f"❌ Google Sheets Connection Error: {e}")
        return None, None
    
def get_upcoming_events():
    """Fetches tracked events from Google Sheets and filters out events that have already happened."""
    rows = load_all_events(use_cache=True)

    upcoming_events = []
    today = now_central().replace(hour=0, minute=0, second=0, microsecond=0)

    for ev in rows:
        title = ev.get("title", "")
        date_string = ev.get("date", "")

        try:
            event_date = datetime.strptime(date_string.strip(), "%Y-%m-%d").replace(tzinfo=CENTRAL_TZ)

            if event_date >= today:
                upcoming_events.append({
                    "title": title,
                    "date": date_string,
                    "parsed_date": event_date
                })
        except ValueError:
            upcoming_events.append({
                "title": title,
                "date": date_string,
                "parsed_date": today
            })

    upcoming_events.sort(key=lambda x: x["parsed_date"])

    return upcoming_events

def send_automated_email(recipient_email, subject, body_text):
    """Bypasses Gmail SMTP completely by dispatching messages through SendGrid's free API wrapper."""
    message = Mail(
        from_email=email_config.SENDER_EMAIL,
        to_emails=recipient_email,
        subject=subject,
        html_content=body_text
    )
    try:
        sg = SendGridAPIClient(email_config.SENDGRID_API_KEY)
        sg.send(message)
        print(f"📧 Email successfully delivered via SendGrid to: {recipient_email}")
    except Exception as e:
        print(f"❌ SendGrid Delivery Failure: {e}") 

# --- Minimal Flask web UI and JSON API ---
app = Flask(__name__)

@app.route("/")
def index():
    return "Moody Center RSVP service is running.", 200

@app.route('/rsvp/<athlete_id>', methods=['GET'])
def rsvp_portal(athlete_id):
    # 1. Query your live Google Sheet for the athlete's name and email
    athlete_name, athlete_email = fetch_live_athlete_info(athlete_id)
    
    # 2. If the supervisor hasn't added this ID yet, block access cleanly
    if not athlete_name:
        return f"<h1>Error: Athlete ID '{athlete_id}' not found in the Google Sheet roster.</h1>", 404
        
    # 3. Grab your filtered upcoming events
    events = get_upcoming_events()
    
    # 4. Pass the live name and events into your HTML template
    return render_template('rsvp.html', name=athlete_name, email=athlete_email, events=events)

@app.route('/submit-rsvp', methods=['POST'])
def submit_rsvp():
    """Handles single-tier checkboxes, appends data to sheets, and pings Mary instantly."""
    athlete_id = request.form.get("athlete_id", "unknown_id")
    athlete_name = request.form.get("athlete_name", "Unknown Athlete")
    athlete_email = request.form.get("athlete_email", "Unknown Email")
    total_events = int(request.form.get("total_events", 0))
    timestamp = timestamp_central()
    
    try:
        # Connect and target your active cloud spreadsheet
        rsvp_sheet = client.open_by_key(SPREADSHEET_ID).worksheet("RSVPs")
        
        going_count = 0
        going_events_list = []
        
        # Extract every single event card choice row-by-row
        for i in range(1, total_events + 1):
            title = request.form.get(f"event_title_{i}")
            date = request.form.get(f"event_date_{i}")
            attendance_check = request.form.get(f"rsvp_{i}") # Looks for 'Going'
            
            if attendance_check == "Going":
                going_count += 1

                going_events_list.append([timestamp, athlete_id, athlete_name, athlete_email, title, date])
            
        # Append compiled responses instantly to Google Sheets
        if going_events_list:
            rsvp_sheet.append_rows(going_events_list)
        
        # Formulate the instant background ping message to Mary
        mary_subject = f"🔔 New RSVP Submission: {athlete_name} ({athlete_id.upper()})"
        
        # Build a clean bulleted list of just the show titles and dates
        events_html_list = ""
        for item in going_events_list:
            # item structure based on your list: [timestamp, athlete_id, athlete_name, athlete_email, title, date]
            show_title = item[4]
            show_date = item[5]
            events_html_list += f"<li><strong>{show_title}</strong> – {show_date}</li>"

        # Formulate the notification email body for Mary
        message_body_html = f"""
            <p>Hi Mary,</p>
            <p><strong>{athlete_name}</strong> ({athlete_id}) has just submitted their monthly RSVP form.</p>
            
            <p>Marked GOING: <strong>{going_count} events</strong></p>
            <p>Shows They Are Attending:</p>
            <ul>
                {events_html_list}
            </ul>
            
            <p><em>The master spreadsheet ledger has been updated automatically.</em></p>
        """
        
        # Trigger the instant email alert to Mary's inbox!
        send_automated_email(email_config.MARYS_EMAIL, mary_subject, message_body_html)
        
        # Show clean mobile success screen to the athlete
        return """
        <body style="font-family: system-ui, sans-serif; display: flex; justify-content: center; align-items: center; height: 100vh; background-color: #f4f6f9; color: #2c3e50;">
            <div style="background: white; padding: 2.5rem; border-radius: 12px; box-shadow: 0 4px 6px rgba(0,0,0,0.05); text-align: center;">
                <h1 style="color: #1abc9c; margin-bottom: 0.5rem;">🎉 Thank You!</h1>
                <p style="color: #7f8c8d; font-size: 1.1rem;">Your choices have been securely locked into Google Sheets.</p>
            </div>
        </body>
        """
    except Exception as e:
        print(f"❌ Critical Submission Error: {e}")
        return "<h1>⚠️ There was an issue saving your responses. Please try again later.</h1>", 500

@app.route('/response', methods=['GET'])
def handle_email_response():
    """Writes confirmed shows to the 'Confirmed' tab and notifies Mary."""
    athlete_id = request.args.get("id", "").strip()
    event_title = request.args.get("event", "").strip()
    event_date = request.args.get("date", "").strip()
    status = request.args.get("status", "").strip().lower()
    timestamp = timestamp_central()

    athlete_name, athlete_email = fetch_live_athlete_info(athlete_id)
    if not athlete_name:
        athlete_name = f"Athlete ({athlete_id})"
        athlete_email = "Unknown"
    
    try:
        if status == "yes":
            spreadsheet = client.open_by_key(SPREADSHEET_ID)
            try:
                confirmed_sheet = spreadsheet.worksheet("Confirmed")
            except gspread.WorksheetNotFound:
                confirmed_sheet = spreadsheet.add_worksheet(title="Confirmed", rows="500", cols="6")
                confirmed_sheet.append_row(["Timestamp", "Athlete ID", "Name", "Email", "Event Title", "Event Date"])

            confirmed_sheet.append_row([
                timestamp,
                athlete_id,
                athlete_name,
                athlete_email,
                event_title,
                event_date,
            ])

            mary_subject = f"✅ Final Event Confirmation: {athlete_name} ({athlete_id})"
            date_line = f" ({event_date})" if event_date else ""
            message_body_html = f"""
                <p>Hi Mary,</p>
                <p><strong>{athlete_name}</strong> ({athlete_id}) confirmed they are still going to:</p>
                <ul>
                    <li><strong>{event_title}</strong>{date_line}</li>
                </ul>
                <p><em>The 'Confirmed' tab in Google Sheets has been updated automatically.</em></p>
            """
            send_automated_email(email_config.MARYS_EMAIL, mary_subject, message_body_html)

            return render_template(
                'response_ack.html',
                heading="You're Locked In! 🎉",
                message=f"We've confirmed your spot for <strong>{event_title}</strong>. Enjoy the show! 🎤🎶🤘",
            )

        elif status == "no":
            mary_subject = f"❌ Active Event Decline: {athlete_name} ({athlete_id})"
            date_line = f" ({event_date})" if event_date else ""
            message_body_html = f"""
                <p>Hi Mary,</p>
                <p><strong>{athlete_name}</strong> ({athlete_id}) let us know they are <strong>not</strong> going to:</p>
                <ul>
                    <li><strong>{event_title}</strong>{date_line}</li>
                </ul>
                <p><em>Not added to the 'Confirmed' tab. This email is so you can tell an active 'no' apart from no response yet.</em></p>
            """
            send_automated_email(email_config.MARYS_EMAIL, mary_subject, message_body_html)

            return render_template(
                'response_ack.html',
                heading="Got It! 👍",
                message=f"Thanks for letting us know you won't make <strong>{event_title}</strong>. We'll catch you at the next one!",
            )

        return "<h1>Invalid response status.</h1>", 400

    except Exception as e:
        print(f"❌ Critical Response Error: {e}")
        return "<h1>⚠️ There was an issue recording your response. Please try again later.</h1>", 500

@app.route('/api/events')
def api_events():
    events = get_upcoming_events()
    # ensure JSON-serializable payload (use original date strings)
    payload = [{'title': e['title'], 'date': e['date']} for e in events]
    return jsonify(payload)


if __name__ == '__main__':
    app.run(debug=True, host="127.0.0.1", port=5000)
