# prooo_8

# AI-Based Weather Agent

## 1. Project Overview

The AI-Based Weather Agent is an intelligent, automated weather monitoring and travel recommendation system developed using Python. It collects real-time weather information from the Open-Meteo API, analyzes the weather conditions using Groq Large Language Models (LLMs), and generates personalized travel recommendations.

The system automatically prepares professional weather briefing emails and delivers them through Gmail SMTP according to a user-defined schedule.

The application provides a console-based interface that allows users to preview weather reports, send emails instantly, test Gmail connectivity, check available Groq models, and schedule automated daily weather updates.
Output:
i)Mail output:
https://mail.google.com/mail/u/0/#inbox/FMfcgzQjhTCCKSHmTPFPppZKxjzpJvzm
https://mail.google.com/mail/u/0/#inbox/FMfcgzQjhTCCKSHdGnmgnWdsjNPDmMxK

ii)Terminal output:
<img width="945" height="923" alt="image" src="https://github.com/user-attachments/assets/7081e743-83b1-4081-94fd-fee198e55ffe" />

## 2. Objectives

- Retrieve real-time weather information using an open-source weather API.
- Identify location details using latitude and longitude.
- Analyze weather conditions using Groq LLM models.
- Generate intelligent travel and weather recommendations.
- Create professional HTML-based weather reports.
- Send automated weather reports through Gmail SMTP.
- Schedule weather updates at specific user-defined times.
- Provide fallback recommendations when AI services are unavailable.

## 3. Technologies Used

| Technology | Purpose |
|---|---|
| Python 3.9+ | Core programming language |
| Open-Meteo API | Weather data collection |
| Groq API | AI-powered weather analysis |
| OpenStreetMap Nominatim | Location identification |
| Gmail SMTP | Automated email delivery |
| JSON | Weather data processing |
| HTML | Professional email formatting |
| Python Scheduler Logic | Time-based automation |
| Logging | Error tracking and monitoring |

## 4. System Architecture

The application follows this workflow:

1. Location Detection – Identifies the location using configured latitude and longitude.
2. Weather Data Collection – Retrieves current, hourly, and daily weather information.
3. AI Processing – Sends collected weather information to Groq LLM.
4. Weather Analysis – Generates intelligent recommendations.
5. Email Generation – Creates a professional HTML weather report.
6. Email Delivery – Sends the report using Gmail SMTP.
7. Scheduling – Automatically repeats the process at configured times.

## 5. Key Features

### Real-Time Weather Monitoring
- Current temperature.
- Feels-like temperature.
- Humidity.
- Rainfall.
- Wind speed and gusts.
- Weather conditions.
- Sunrise and sunset.
- Hourly weather forecasts.
- UV index and visibility.

### AI-Powered Recommendations

The Groq LLM analyzes weather information and generates recommendations related to:

- Weather summary.
- Umbrella requirements.
- Vehicle selection.
- Clothing suggestions.
- Health precautions.
- Best time for outdoor activities.
- Additional travel guidance.

### Automated Email Reports

The application generates professional email reports containing:

- Current weather conditions.
- Location information.
- Travel recommendations.
- Next 12 hours of weather forecasts.
- Temperature and rainfall details.

### Scheduled Automation

Users can configure multiple daily execution times.

Example:

- 07:00 AM
- 12:00 PM
- 06:00 PM

The system prepares weather information before the scheduled delivery time and automatically sends the report.

### Fallback Mechanism

If Groq AI models are unavailable, the application uses predefined rule-based recommendations to ensure that weather reports can still be generated.

## 6. Project Structure

```text
Weather-Agent/
│
├── app.py
│
├── .env
│
├── .gitignore
│
├── agent.log
│
└── README.md
```

## 7. Configuration

Configure the following details inside `app.py`:

```python
LATITUDE = 11.00555
LONGITUDE = 76.96612

SENDER_EMAIL = ""
RECEIVER_EMAIL = ""

SCHEDULE_TIMES = ["07:00:00"]
```

The latitude and longitude determine the location for weather monitoring.

## 8. Environment Variables

The application requires the following credentials:

```env
GROQ_API_KEY=your_groq_api_key
GMAIL_APP_PASSWORD=your_gmail_app_password
```

The sender and receiver email addresses can be entered when the application starts.

**Security Note:** Never upload API keys, Gmail App Passwords, or other confidential credentials to GitHub.

Add the following to `.gitignore`:

```text
.env
__pycache__/
*.pyc
agent.log
```

## 9. Installation and Execution

### Step 1: Clone the Repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
```

### Step 2: Navigate to the Project Folder

```bash
cd Weather-Agent
```

### Step 3: Run the Application

```bash
python app.py
```

### Step 4: Enter Configuration Details

Provide:
- Sender Gmail address.
- Receiver Gmail address.
- Gmail App Password.
- Groq API Key.

### Step 5: Select an Operation

The application provides the following menu:

```text
          WEATHER AGENT

1. Preview report (no mail)
2. Send report now
3. Start scheduler
4. Check Groq models
5. Test Gmail login
0. Exit

Choose:
```

## 10. Application Operations

| Option | Description |
|---|---|
| 1 | Preview weather report without sending an email |
| 2 | Generate and send a weather report immediately |
| 3 | Start automated weather scheduling |
| 4 | Check available and working Groq models |
| 5 | Test Gmail SMTP authentication |
| 0 | Exit the application |

## 11. Expected Output

After successful execution, the application displays:

- Weather data retrieval status.
- Detected location.
- Current weather conditions.
- AI-generated recommendations.
- Gmail authentication status.
- Email delivery confirmation.
- Next scheduled execution time.

Example:

```text
WEATHER AGENT

Location: 11.00555, 76.96612

Fetching weather...

Asking Groq for advice...

Advice generated by Groq Model

Gmail login OK

Mail sent successfully.

Scheduler started.
```

## 12. Error Handling and Reliability

The application includes:

- HTTP request retries.
- Network error handling.
- API failure handling.
- Multiple Groq model selection.
- Rule-based recommendation fallback.
- Gmail authentication error handling.
- Email delivery retries.
- Scheduled execution monitoring.
- Logging for debugging and troubleshooting.

## 13. Future Enhancements

- Automatic GPS-based location detection.
- Weather alerts and notifications.
- Multiple-location monitoring.
- Interactive web dashboard.
- Weather trend visualization.
- Personalized travel planning.
- WhatsApp notification integration.
- Advanced weather prediction and analytics.

## 14. Conclusion

The AI-Based Weather Agent demonstrates the integration of real-time weather APIs, Large Language Models, and automated email services into a single Python application.

By combining weather monitoring, AI-powered recommendations, and scheduled email delivery, the system reduces manual effort and provides useful weather-based travel guidance.

The project demonstrates practical applications of Generative AI, API integration, automation, and intelligent decision-support systems.
