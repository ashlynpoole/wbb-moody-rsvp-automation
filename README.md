# Moody Center WBB Athlete RSVP & Reminder Automation

An automated event scraping, email broadcast, RSVP tracking, and reminder system built with **Python**, **Flask**, **Google Sheets (`gspread`)**, **SendGrid**, **Render**, and **GitHub Actions**.

## Overview

This system automates athlete event RSVPs for Moody Center events:

1. **Event Scraping (`scraper.py`):** Pulls upcoming Moody Center events weekly and writes them to the `Events` tab in Google Sheets.
2. **Monthly Broadcast (`broadcast.py`):** Emails the athlete roster every month with direct, personalized one-click RSVP links showing upcoming Moody events.
3. **RSVP Web App (`app.py`):** Hosted on **Render**, greets each athlete personally and allows them to mark events they'd like to attend. They never have to log into an external portal, the RSVPs sreadsheet is updated automatically and the supervisor is immediately notified when an athlete responds.
4. **7-Day Confirmation Gate (`reminder.py`):** Checks daily for upcoming events taking place in 7 days (`America/Chicago`) and sends automated reminders to athletes who either confirm their attendance or let us know they can't make it.

---

## Athlete Setup: How to Mark the Sender as "Not Spam"

Because RSVP invitations and reminders are sent automatically via SendGrid, the first email may land in your **Spam** or **Junk** folder. **Every athlete should complete the steps below once** for their email app so future RSVP links and reminders go straight to your inbox.

### Gmail (Web & Mobile App)
1. Open **Gmail** and go to the **Spam** folder (in the left sidebar on desktop, or tap the **☰ menu → Spam** on iPhone/Android).
2. Find and open the Moody Center RSVP email.
3. At the top of the message, click **Report not spam** (or **Not spam**).
4. Open the email from your **Inbox**, hover over or tap the sender's name/address, and **Add to Contacts** so Gmail never filters future emails.

### Apple Mail (iPhone, iPad, & Mac)
1. Open the **Mail** app and go to your **Junk** folder.
2. **On iPhone/iPad:** Swipe left on the RSVP email, tap **More** (or open the email and tap the folder/flag icon), and move it to **Inbox** (or mark as **Not Junk**).
3. **On Mac:** Select the email in **Junk** and click **Not Junk** in the banner/toolbar (or drag it into your **Inbox**).
4. Tap or click the sender's email address at the top of the message and choose **Create New Contact** (or **Add to VIPs**).

### Outlook (Web, Desktop, & Mobile App)
1. Open **Outlook** and go to your **Junk Email** folder.
2. Select or open the Moody Center RSVP email.
3. Click **It's not junk** (or right-click → **Junk → Not Junk**) to move it back to your Inbox.
4. Add the sender address to your **Contacts** or **Safe Senders** list under **Settings → Mail → Junk email**.

---

## Architecture & Project Structure

| File / Directory | Purpose |
| :--- | :--- |
| `app.py` | *Core live Flask web service (hosted on Render)** — powers the entire interactive RSVP workflow |
| `scraper.py` | Scrapes upcoming Moody Center events and updates Google Sheets |
| `broadcast.py` | Sends scheduled monthly RSVP blast emails via SendGrid |
| `reminder.py` | Sends daily automated reminders for events occurring in 7 days (`America/Chicago`) |
| `events_sheets.py` | Google Sheets (`gspread`) helper functions for reading/writing events |
| `email_config.example.py` | Template configuration file showing required SendGrid and notification variables |
| `requirements.txt` | Python dependencies (`Flask`, `gunicorn`, `gspread`, `sendgrid`, `tzdata`, etc.) |
| `.github/workflows/` | GitHub Actions cron and manual (`workflow_dispatch`) automation workflows |

---

## Automated Schedules (GitHub Actions)

All scheduled workflows run in **UTC** aligned to **Central Time (`America/Chicago`)** and can also be triggered manually anytime from the **Actions** tab via **Run workflow**:

* **`scrape.yml` (Run Moody scraper):** Runs Mondays at 9:00 AM CST (`0 15 * * 1` UTC) to refresh upcoming events.
* **`reminder.yml` (Daily RSVP Reminders):** Runs daily to send reminders for upcoming events that are exactly a week away.
* **`broadcast.yml` (Monthly RSVP Broadcast):** Runs on the 1st of each month to send out the monthly RSVP schedule.

---

## Deployment & Environment Configuration

### Render (Flask Web App)
* **Start Command:** `gunicorn app:app`
* **Secret Files:** `google_credentials.json` is mounted as a Render Secret File.
* **Environment Variables:** Configure `SENDGRID_API_KEY`, `SENDER_EMAIL`, `BASE_URL` (your `.onrender.com` URL), and sheet/notification variables in the Render dashboard.

### GitHub Actions Secrets
Repository secrets (configured under **Settings → Secrets and variables → Actions**) are injected at runtime and never committed to Git:
* `GOOGLE_CREDENTIALS_JSON` — Service account JSON written dynamically to `google_credentials.json` during workflow runs.
* SendGrid & email configuration secrets — Written dynamically to `email_config.py` / environment variables before executing scripts.

### 1. Google Sheets & Service Account Setup
1. **Create a Google Cloud Project:** Go to the [Google Cloud Console](https://console.cloud.google.com/) and create a new project.
2. **Enable APIs:** Open **APIs & Services → Library** and enable both the **Google Sheets API** and the **Google Drive API**.
3. **Create a Service Account:** Go to **APIs & Services → Credentials → Create Credentials → Service Account**, give it a name, and finish creation.
4. **Download the JSON Key:** Open the service account, go to the **Keys** tab, click **Add Key → Create new key → JSON**, and save the downloaded file locally as `google_credentials.json` (never commit this file to Git).
5. **Share Your Google Sheet:** Open your tracking spreadsheet in Google Sheets, click **Share**, and add the service account's `client_email` (from inside `google_credentials.json`) as an **Editor**.
6. **Verify Required Worksheet Tabs:** Ensure your spreadsheet contains the expected tabs (such as `Events`, `Roster`, and `RSVPs` / `Confirmed`) matching `events_sheets.py`.

### SendGrid Setup
All automated broadcasts, reminders, and staff notifications send through SendGrid. To configure email delivery for a new environment:

1. **Create a SendGrid Account:** Sign up for a free SendGrid account and complete initial account verification.
2. **Verify a Sender Identity:** Go to **Settings → Sender Authentication** in the SendGrid dashboard and verify either a **Single Sender** (the exact email address you plan to send from) or your sending domain. *SendGrid will reject emails until the sender address is verified.*
3. **Generate an API Key:** Navigate to **Settings → API Keys**, click **Create API Key**, grant **Mail Send** permissions (or **Full Access**), and copy the generated key (`SG....`) immediately—it is only shown once.
4. **Add Credentials to Your Environments:**
   * **Local (`email_config.py`):** Paste your `SENDGRID_API_KEY` and verified `SENDER_EMAIL` into your local `email_config.py`.
   * **Render:** Add `SENDGRID_API_KEY` and `SENDER_EMAIL` under **Environment → Environment Variables** in your Render service settings.
   * **GitHub Actions:** Save your SendGrid credentials under **Settings → Secrets and variables → Actions** so `broadcast.yml` and `reminder.yml` can inject them at runtime.

### Local Setup (`email_config.py`)
1. **Clone the repository and install dependencies:**
   ```bash
   git clone [https://github.com/ashlynpoole/wbb-moody-rsvp-automation.git](https://github.com/ashlynpoole/wbb-moody-rsvp-automation.git)
   cd wbb-moody-rsvp-automation
   pip install -r requirements.txt
2. **Configuration:** `email_config.py` and `google_credentials.json` are excluded from Git via `.gitignore` so credentials stay private. To run the scripts locally, copy the example config file and fill in your SendGrid and notification details:

```bash
cp email_config.example.py email_config.py

(On Windows PowerShell: Copy-Item email_config.example.py email_config.py)

...

