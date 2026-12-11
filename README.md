# Automated Court Booker

A Python automation project that books courts at Badminton North Harbour facilities in Auckland, New Zealand. It searches for the earliest or longest contiguous available time slots that match user-defined preferences and completes the full booking and payment process end-to-end.

_README last updated on December 11th, 2026

## Table of Contents

- [Table of Contents](#table-of-contents)
- [Features](#features)
- [Tech Stack](#tech-stack)
  - [Core Language](#core-language)
  - [Key Libraries](#key-libraries)
  - [Time \& Date Handling](#time--date-handling)
  - [Testing Framework](#testing-framework)
  - [Configuration Tools](#configuration-tools)
  - [Deployment](#deployment)
  - [Development \& Tooling](#development--tooling)
  - [Version Control](#version-control)
- [How It Works](#how-it-works)
  - [Booking Algorithm](#booking-algorithm)
  - [Local Execution Flow](#local-execution-flow)
  - [Windows Task Scheduler Execution Flow](#windows-task-scheduler-execution-flow)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Local Development Setup](#local-development-setup)
- [Configuration](#configuration)
  - [config.json Options](#configjson-options)
  - [Environment Variables](#environment-variables)
- [Testing](#testing)
- [Windows Task Scheduler Deployment](#windows-task-scheduler-deployment)
  - [1. Batch Script](#1-batch-script)
  - [2. Scheduling the Task](#2-scheduling-the-task)
    - [Task Configuration](#task-configuration)
  - [3. Verifying the Deployment](#3-verifying-the-deployment)
  - [4. Packaging for Another Computer](#4-packaging-for-another-computer)
    - [Building the Package](#building-the-package)
    - [Setting Up the Other Computer](#setting-up-the-other-computer)
- [Troubleshooting](#troubleshooting)
  - [Common Issues](#common-issues)
  - [Task Scheduler](#task-scheduler)
- [Limitations](#limitations)
- [Future Improvements](#future-improvements)
- [License](#license)
- [Author](#author)
- [Disclaimer](#disclaimer)
- [Acknowledgments](#acknowledgments)

## Features

- **Smart Scheduling**: Books courts up to three weeks in advance based on a configurable weekly schedule and user preferences
- **Intelligent Slot Detection**: Automatically finds the earliest or longest contiguous available time slot within user-defined start and end times, making multiple sequential bookings if required
- **Multi-Location Support**: Supports booking at both Bond Crescent and Corinthian Drive facilities
- **Flexible Time Preferences**: Define custom start and end time constraints for each day of the week
- **Automated Payment**: Completes court payments automatically using account credit
- **Automatic Retries**: Retries with the next available court if a booking fails, stopping after two failures in a row
- **Deployment Ready**: Structured for deployment on Windows Task Scheduler for autonomous, unattended execution
- **Credit Balance Tracking**: Retrieves and reports account credit balance before and after bookings
- **Comprehensive Testing**: Includes a pytest test suite covering core booking, scheduling, browser and user logic

## Tech Stack

### Core Language

- **Python 3.14+** — Primary language used for automation, scheduling logic, and API interactions

### Key Libraries

- **requests** — Handles HTTP communication with the booking system APIs
- **playwright** — Automates a real Chrome browser for login, booking and payment; uses a persistent Chrome profile to pass reCAPTCHA v3 checks
- **python-dotenv** — Manages environment variables for credentials and configuration

### Time & Date Handling

- **zoneinfo (stdlib)** — Ensures correct date calculations using the `Pacific/Auckland` timezone

### Testing Framework

- **pytest** — Test framework used for validating booking, scheduling, browser and user logic

### Configuration Tools

- **JSON** — Human-readable configuration for schedules, locations, and preferences
- **Environment Variables** — Secure handling of credentials and deployment settings

### Deployment

- **Windows Task Scheduler** — Local scheduled execution for autonomous, unattended bookings
- **Batch script (`run_booker.bat`)** — Runs the packaged application or the application from the virtual environment, and logs output to `logs/run.log`
- **PyInstaller** — Packages the application into a standalone `court-booker.exe` for other Windows computers

### Development & Tooling

- **Virtual environments (venv)** — Dependency isolation for local development
- **pip** — Python package management

### Version Control

- **Git / GitHub** — Source control and project hosting

## How It Works

### Booking Algorithm

The project uses a sliding-window-style approach to find optimal court slots:

- Scans all courts within the configured time range
- Identifies the earliest (default) or longest contiguous sequence of available time slots, based on the day's priority
- Books the entire sequence in a single booking transaction
- Continues searching for and booking additional suitable slots if available (only one court can be booked per hour)
- Retries with the next available court if a booking fails, stopping after two failures in a row
- Stops once no further qualifying slots are found

### Local Execution Flow

1. **Date Calculation**: Determines the booking date up to three weeks in advance using the Pacific/Auckland timezone
2. **Config Loading**: Loads booking criteria from the local `config.json`
3. **Schedule Check**: Checks whether booking criteria is set for the calculated day of the week
4. **Public Schedule Fetch**: Retrieves the day-specific court schedule using an unauthenticated session to check for court availability before logging in
5. **Court Selection**: Identifies the earliest or longest contiguous available time slot within user-defined start and end times ([Booking Algorithm](#booking-algorithm))
6. **Authentication**: Logs in through a Chrome browser (Playwright) and establishes an authenticated session
7. **Timing Check**: Waits until the booking window opens to the public before carrying on; the application exits early if the wait time exceeds 121 seconds
8. **Book Courts**: Loads the booking page shortly before the booking window opens, then books the pre-identified courts as soon as it opens
9. **Payment**: Automatically completes payment using account credit
10. **Booking Loop**: Repeats court schedule fetching (4), slot selection (5), booking (8), and payment (9) until no suitable courts remain, retrying with the next available court if a booking fails
11. **Confirmation**: Displays the updated account credit balance
12. **Cleanup**: Logs out and closes the session and browser

### Windows Task Scheduler Execution Flow

When deployed with Windows Task Scheduler, the execution follows this automated workflow:

1. **Task Scheduler Trigger**: Windows Task Scheduler starts the task at the designated time (e.g., 23:58 NZ time)
2. **Batch Script**: The task runs `run_booker.bat`, which switches to the project directory
3. **Environment Setup**: The script runs the packaged `court-booker.exe` if present, otherwise the project's virtual environment Python, and the application loads environment variables from `.env`
4. **Main Function Runs**: Executes the complete booking workflow (steps 1-12 from [Local Execution Flow](#local-execution-flow))
5. **Logs Saved**: Execution output is timestamped and appended to `logs/run.log` for monitoring

This automated process runs once per day without any manual intervention.

## Project Structure

```
automated-court-booker/
├── app/
│   ├── booking.py            # Court availability, optimisation, booking, and payment logic
│   ├── browser.py            # Playwright browser automation for login, booking, and payment
│   ├── config_loader.py      # JSON config loader (local file)
│   ├── constants.py          # Shared constants (timezone, timing, defaults, location IDs)
│   ├── models.py             # BookingCriteria and BookingInformation dataclasses
│   ├── scheduler.py          # Timing logic and booking criteria resolution
│   ├── user.py               # Authentication and user session logic
│   ├── utils.py              # API response status checks
│   └── __init__.py
│
├── tests/
│   ├── conftest.py           # Shared test helpers
│   ├── test_booking.py       # Booking logic tests
│   ├── test_browser.py       # Browser booking and payment flow tests
│   ├── test_config_loader.py # Config loader tests
│   ├── test_scheduler.py     # Timing and booking criteria tests
│   ├── test_user.py          # User logic tests
│   ├── test_utils.py         # Utility tests
│   └── __init__.py
│
├── chrome_profile/           # Chrome profile used by Playwright (not committed)
├── logs/                     # Windows Task Scheduler run logs (not committed)
├── build-exe.ps1             # Packages the app into a standalone .exe
├── config.json               # Booking preferences
├── install-task.ps1          # Creates the Windows Task Scheduler task
├── main.py                   # Main application entry point
├── pytest.ini                # Pytest configuration
├── requirements.txt          # Production dependencies
├── requirements-dev.txt      # Development & testing dependencies
├── run_booker.bat            # Batch script run by Windows Task Scheduler
├── .env.example              # Environment variables template
├── .gitignore
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.14 or higher
- pip package manager
- Google Chrome (used by Playwright)
- Valid Badminton North Harbour account credentials
- Recommended VS Code extensions:
  - Python
  - Ruff

### Local Development Setup

1. **Clone the repository**

   ```bash
   git clone https://github.com/vincenttao04/automated-court-booker.git
   cd automated-court-booker
   ```

2. **Create and activate a virtual environment** (optional but recommended)

   ```bash
   # One-time setup
   python -m venv venv

   # Windows (PowerShell)
   venv\Scripts\activate

   # OR Windows (Command Prompt)
   venv\Scripts\activate.bat

   # OR macOS/Linux/Git Bash
   source venv/bin/activate
   ```

3. **Install dependencies**

   ```bash
   # For local development (includes pytest and PyInstaller)
   pip install -r requirements-dev.txt

   # For production deployment (Windows Task Scheduler)
   pip install -r requirements.txt
   ```

4. **Configure environment variables**

   Copy the `.env.example` file to `.env`:

   ```bash
   cp .env.example .env
   ```

   Edit `.env` and add your credentials:

   ```env
   ## Login Credentials
   USER_NUMBER="your_user_number"
   USER_PASSWORD="your_user_password"

   ## API Endpoints (already configured)

   ## Chrome Profile
   CHROME_PROFILE_PATH="path/to/chrome_profile"
   ```

5. **Configure booking preferences**

   Edit `config.json` to define your booking schedule and preferences

   ```json
   {
     "price_per_court": 27,
     "schedule": {
       "monday": null,
       "tuesday": null,
       "wednesday": { "start": "19:00", "end": "21:00" },
       "thursday": null,
       "friday": null,
       "saturday": null,
       "sunday": {
         "start": "12:00",
         "end": "19:00",
         "location": "corinthian_drive"
       }
     }
   }
   ```

6. **Run the application**
   ```bash
   python main.py
   ```

## Configuration

### config.json Options

| Field                     | Type      | Description                                     | Required |
| ------------------------- | --------- | ----------------------------------------------- | -------- |
| `price_per_court`         | int       | Price per hour slot                             | Yes      |
| `schedule`                | dict      | Weekly booking schedule by day                  | Yes      |
| `schedule.<day>`          | dict/null | Day-specific settings or `null` to skip booking | Yes      |
| `schedule.<day>.start`    | string    | Preferred start time (24-hour format: "HH:MM")  | No       |
| `schedule.<day>.end`      | string    | Preferred end time (24-hour format: "HH:MM")    | No       |
| `schedule.<day>.location` | string    | Location override for specific day              | No       |
| `schedule.<day>.priority` | string    | Slot priority: `"earliest"` or `"longest"`      | No       |

**Time Format Notes:**

- Times must be in 24-hour format (e.g. `"19:00"`, not `"7:00 PM"`)
- Leading zeros are required (e.g. `"09:00"`)
- If `start` is omitted, defaults to `"06:00"`
- If `end` is omitted, defaults to `"23:00"`
- If location is omitted, defaults to `"bond_crescent"`
- If priority is omitted, defaults to `"earliest"`
- If a day is set to `null`, no booking attempt is made

### Environment Variables

See `.env.example` for all required variables. Key variables:

- `USER_NUMBER`: Your Badminton North Harbour account user number
- `USER_PASSWORD`: Your Badminton North Harbour account user password
- `CHROME_PROFILE_PATH`: Folder for the Chrome profile Playwright uses to log in and book (created on first run if it does not exist)

## Testing

The project includes a comprehensive test suite using pytest:

```bash
# Run all tests
python -m pytest -v

# Run tests with output printed
python -m pytest -v -s

# Run a specific test file
python -m pytest tests/test_booking.py -v
```

## Windows Task Scheduler Deployment

This project is deployed as a scheduled Windows Task Scheduler task that runs automatically on a local Windows machine. The deployment uses a batch script to run the application from the project's virtual environment.

AWS Lambda is no longer used, as the booking system's reCAPTCHA v3 checks fail from AWS servers. Running locally with a real Chrome profile passes these checks.

### 1. Batch Script

`run_booker.bat` is provided to run the application from Windows Task Scheduler. It:

1. Switches to the project directory and creates `logs/` if it does not exist
2. Runs `court-booker.exe` if present (see [4. Packaging for Another Computer](#4-packaging-for-another-computer)), otherwise runs `main.py` using the virtual environment's Python (`venv\Scripts\python.exe`)
3. Appends all output to `logs/run.log`

Ensure the virtual environment is set up before scheduling the task.

### 2. Scheduling the Task

The batch script is triggered automatically using **Windows Task Scheduler**.

#### Task Configuration

1. Open **Task Scheduler → Create Task**
2. Configure the task:
   - **Name**: `automated-court-booker` (or your preferred name)
   - **Trigger**: Daily at 23:58, with **Synchronize across time zones** unticked (otherwise the task shifts by an hour when daylight saving changes)
   - **Action**: Start a program → `run_booker.bat` in the project root
   - **Conditions**: Tick **Wake the computer to run this task**; untick **Start the task only if the computer is on AC power** if it may run on battery

   Note: Windows Task Scheduler may start the task late if the computer is asleep or busy. For this reason, the task is set to 23:58 instead of 00:00. The application includes timing logic (`resolve_target`) that waits until the target booking time before booking. If the wait exceeds 121 seconds, the application exits early.

3. **Click OK** to create the task

This configuration triggers the application once per day just before midnight (local time).

### 3. Verifying the Deployment

To verify the deployment:

**Option 1: Create a test trigger**

1. Temporarily set `TARGET_TIME` in `app/constants.py` to a few minutes ahead
2. Add a one-time trigger to the task, set to start about two minutes before that time
3. Monitor `logs/run.log` for execution
4. Restore `TARGET_TIME` to `"00:00:00"` afterwards

**Option 2: Run the batch script manually**

1. Double-click `run_booker.bat` in the project root
2. Outside the booking window, the run exits early with `wait time exceeds 121 seconds`, which still confirms the setup works

**Check `logs/run.log`** for:

- Successful execution
- Correct New Zealand timestamps
- Expected output messages

**Expected output on a booking day:**

```
[2026-09-26 23:58:01.104] ======== AUTOMATED COURT BOOKER ========

[2026-09-26 23:58:01.105] loading config from local file
[2026-09-26 23:58:05.412] fetch court schedule: bond_crescent, 2026-10-18, between 19:00 and 21:00
[2026-09-26 23:58:05.413] identifying courts based on priority: earliest
[2026-09-26 23:58:05.413] longest availability: 2 slots/hours
[2026-09-26 23:58:05.413] court 3, between 19:00 and 21:00

[2026-09-26 23:58:06.020] browser: warming up session
[2026-09-26 23:58:09.231] browser: navigating to login page
[2026-09-26 23:58:09.874] browser: entering credentials
[2026-09-26 23:58:15.102] browser: submitting login

[2026-09-26 23:58:18.330] login successful: 123456
[2026-09-26 23:58:18.512] credit_balance: 108.00

[2026-09-26 23:58:18.513] time until target: 0:01:41.487000

[2026-09-26 23:59:52.001] browser: loading booking page
[2026-09-26 23:59:53.614] browser: ready with 6.3857s to spare
[2026-09-27 00:00:00.001] browser: creating booking
[2026-09-27 00:00:03.208] browser: proceeding to payment
[2026-09-27 00:00:05.946] browser: payment url retrieved

[2026-09-27 00:00:07.120] (1) court payment successful - check email for confirmation/receipt

[2026-09-27 00:00:07.410] fetch court schedule: bond_crescent, 2026-10-18, between 19:00 and 21:00
[2026-09-27 00:00:07.411] identifying courts based on priority: earliest
[2026-09-27 00:00:07.411] no available courts found

[2026-09-27 00:00:07.602] credit_balance: 54.00

[2026-09-27 00:00:07.603] waiting 10 seconds before logging out...
[2026-09-27 00:00:17.811] logout successful: 123456

[2026-09-27 00:00:17.812] ================ FINISH ================
```

### 4. Packaging for Another Computer

The application can be packaged into a standalone `court-booker.exe` using PyInstaller, so it can run on another Windows computer without installing Python or any dependencies. The other computer only needs Google Chrome.

#### Building the Package

On the development machine, with `requirements-dev.txt` installed:

```powershell
powershell -ExecutionPolicy Bypass -File build-exe.ps1
```

This creates `dist/court-booker.zip` (and the same folder unzipped at `dist/court-booker/`), containing:

- `court-booker.exe` and `_internal/` — the application, with Python and all dependencies bundled
- `run_booker.bat` — runs `court-booker.exe` and logs output to `logs/run.log`
- `install-task.ps1` — creates the Windows Task Scheduler task
- `config.json` and `.env.example`

Each build replaces the existing `build/` and `dist/` directories. Rebuild and resend the zip after any code or `config.json` change.

#### Setting Up the Other Computer

1. Unzip `court-booker.zip` to a folder in the user's own folder (e.g. `C:\Users\<name>\court-booker\`)
   - Avoid `C:\Program Files`, as the app writes logs and the Chrome profile to its own folder, which needs administrator rights there
   - Avoid OneDrive-synced folders (such as Desktop or Documents), as syncing the Chrome profile while in use can lock or corrupt it
2. Copy `.env.example` to `.env` and add the account credentials
3. Set `CHROME_PROFILE_PATH` in `.env` to either:
   - a copy of that computer's own Chrome profile (recommended, see below), or
   - a new folder (e.g. `"chrome_profile"`), created on the first run

   To copy the Chrome profile, fully close Chrome, then run the following in PowerShell. Replace `$chromeProfile` with the profile to copy (shown as the last part of **Profile Path** at `chrome://version`, e.g. `Default` or `Profile 1`) and `$dst` with the app folder's `chrome_profile` path:

   ```powershell
   # Should print nothing; if it lists processes, Chrome is still running
   Get-Process chrome -ErrorAction SilentlyContinue

   $src = "$env:LOCALAPPDATA\Google\Chrome\User Data"
   $chromeProfile = "Default" # or another profile
   $dst = "C:\Users\<name>\court-booker\chrome_profile"

   # Remove any previous copy
   Remove-Item "$dst\Default" -Recurse -Force -ErrorAction SilentlyContinue
   Remove-Item "$dst\Local State" -Force -ErrorAction SilentlyContinue

   # Copy the profile, and Local State (holds the key needed to read the profile's cookies)
   New-Item -ItemType Directory "$dst\Default" -Force | Out-Null
   Copy-Item "$src\$chromeProfile\*" "$dst\Default" -Recurse -Force
   Copy-Item "$src\Local State" "$dst\Local State" -Force

   # Each should print True
   Test-Path "$dst\Default\Network\Cookies"
   Test-Path "$dst\Default\Preferences"
   Test-Path "$dst\Default\History"
   Test-Path "$dst\Local State"
   ```

   Then set `CHROME_PROFILE_PATH` in `.env` to the `$dst` path (the path to the `chrome_profile` folder). Run the same commands again to refresh the copy later.
4. Right-click `install-task.ps1` → **Run with PowerShell** to create the task (daily at 23:58, wakes the computer, allowed on battery)
5. Verify the deployment using Option 2 from [3. Verifying the Deployment](#3-verifying-the-deployment)

Note: A new Chrome profile has no browsing history, so reCAPTCHA v3 checks may fail more often at first. A few test runs before relying on it can help.

## Troubleshooting

### Common Issues

**"LOGIN FAILED"**

- Verify that `USER_NUMBER` and `USER_PASSWORD` are correct
- Ensure the account is active and in good standing

**"No available courts found"**

- Adjust the preferred time range in `config.json`
- Check whether courts are already fully booked for the target date
- Verify the configured location is correct

**"FETCH COURT AVAILABILITY FAILED"**

- Check your internet connection
- Verify API endpoints are accessible
- Confirm the booking system is not undergoing maintenance

**"Payment Success" not found**

- Insufficient credit balance
- Payment processing error (check email for details)

**"Security verification failed"**

- The booking system's reCAPTCHA v3 check rejected the request
- Ensure `CHROME_PROFILE_PATH` points to the same Chrome profile on every run
- Failed bookings are retried automatically; failed logins can be retried on the next run

### Task Scheduler

**Issue: Task not running at 23:58**

- Ensure the computer is on and awake, or that **Wake the computer to run this task** is ticked
- Check **Allow wake timers** is enabled in Windows power options
- Some laptops do not wake from sleep with the lid closed; keep the laptop plugged in and awake overnight
- If the task runs an hour early or late after daylight saving changes, untick **Synchronize across time zones** on the task's trigger

**Issue: "wait time exceeds 121 seconds"**

- The task started too late (e.g. the computer was asleep), so the application exited early
- Check the task's last run time in Task Scheduler

**Issue: No output in `logs/run.log`**

- Verify the virtual environment exists at `venv/` (or, if packaged, that `court-booker.exe` is in the same folder as `run_booker.bat`)

## Limitations

- **Booking window constraints**: The application can only book courts within the venue's allowed advance booking window (up to three weeks ahead). This is an external limitation.
- **Sequential execution**: Court availability is checked and booked sequentially to avoid double bookings. The application does not perform parallel booking attempts.
- **Limited retry logic**: If a booking fails before it is created, the application retries with the next available court, stopping after two failures in a row. Other failures (such as availability fetch or payment errors) end the run without retries.
- **Requires a running machine**: The computer must be on and awake shortly before midnight for bookings to run. This is a limitation of local deployment.
- **Dependency on external system availability**: Successful booking depends on the stability and responsiveness of the Badminton North Harbour booking system. This is an external limitation.
- **Limited error recovery**: Partial failures (such as payment issues after booking) may require manual review via the confirmation email.

## Future Improvements

1. **Web dashboard**: Create a UI for managing preferences and viewing booking history
2. **Better error handling**: More granular error messages and retry logic (proper Exception handling)
3. Add output screenshots for each scenario (no credit, no courts, successful booking)

## License

© 2026 Vincent Tao. All rights reserved.

This repository is made public for portfolio and educational viewing only.
No permission is granted to use, copy, modify, or distribute this code.

## Author

**Vincent Tao** - [@vincenttao04](https://github.com/vincenttao04)

## Disclaimer

This tool is designed for personal use to automate legitimate court bookings. Users are responsible for:

- Complying with Badminton North Harbour's terms of service
- Not abusing the booking system
- Ensuring bookings are actually used (not hoarding courts)
- Respecting fair usage policies

## Acknowledgments

- Badminton North Harbour for providing the booking platform
- The Python community for excellent libraries and tools

---

**Note**: This is an independent project and is not officially affiliated with or endorsed by Badminton North Harbour.
