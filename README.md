# Telegram Calendar Bot

A simple yet powerful Telegram bot that helps you create Google Calendar events through a conversational interface. Hosted on a Google Cloud VM, this bot syncs with your calendar to manage reminders and appointments effortlessly.

![Bot Demo](demo.gif)  <!-- Placeholder for a demo GIF -->

## Features

- **Conversational Event Creation**: Simply send a message, and the bot guides you through creating a calendar event.
- **Google Calendar Sync**: Events are automatically added to your primary Google Calendar.
- **Conflict Detection**: The bot warns you if there's a scheduling conflict and asks for confirmation.
- **Timezone Aware**: Set your timezone with a simple command to create events in your local time, no matter where you are.
- **Customizable Time**: While the bot defaults to 3:00 PM, you can easily set a custom time for your event.
- **Secure**: Your Google Calendar credentials are safe, with OAuth2 tokens stored securely.
- **Open Source**: The entire project is open source, so you can host it yourself and customize it to your needs.

## Prerequisites

Before you begin, ensure you have the following:

- A **Telegram Account** and a **Telegram Bot Token**.
- A **Google Cloud Platform (GCP) Account**.
- **Python 3.11** or higher installed on your local machine.

## Setup and Deployment

Follow these steps to set up and deploy your own Telegram Calendar Bot.

### Step 1: Create a Telegram Bot

1.  Open Telegram and search for the **@BotFather** bot.
2.  Start a chat with BotFather and send the `/newbot` command.
3.  Follow the instructions to choose a name and username for your bot.
4.  BotFather will provide you with a **bot token**. Keep this token safe, as you'll need it later.

### Step 2: Set Up Your Google Cloud Project

1.  **Create a new GCP project** in the [Google Cloud Console](https://console.cloud.google.com/).
2.  **Enable the Google Calendar API**:
    -   Go to **APIs & Services > Library**.
    -   Search for "Google Calendar API" and enable it for your project.
3.  **Configure the OAuth Consent Screen**:
    -   Go to **APIs & Services > OAuth consent screen**.
    -   Choose **External** and click **Create**.
    -   Fill in the required information (app name, user support email, and developer contact information).
    -   On the **Scopes** page, you can leave it blank for now.
    -   On the **Test users** page, add the Google account you want to use with the bot.
4.  **Create OAuth 2.0 Client Credentials**:
    -   Go to **APIs & Services > Credentials**.
    -   Click **Create Credentials > OAuth client ID**.
    -   Select **Desktop app** as the application type.
    -   Click **Create**.
    -   A window will appear with your client ID and client secret. Click **Download JSON** to save the credentials file.
    -   Rename the downloaded file to `credentials.json`.

### Step 3: Set Up Your Google Cloud VM

1.  **Create a new VM instance** in the [Google Cloud Console](https://console.cloud.google.com/compute/instances).
2.  Choose the **e2-micro** machine type to use the Always Free tier.
3.  Select one of the eligible US regions: `us-west1` (Oregon), `us-central1` (Iowa), or `us-east1` (South Carolina).
4.  For the boot disk, select **Ubuntu 22.04 LTS**.
5.  Allow **HTTP** and **HTTPS** traffic in the firewall settings.
6.  Click **Create**.

### Step 4: Configure and Run the Bot

1.  **Connect to your VM** using SSH.
2.  **Clone the repository**:
    ```bash
    git clone https://github.com/your-username/telegram-calendar-bot.git
    cd telegram-calendar-bot
    ```
3.  **Install dependencies**:
    ```bash
    sudo apt-get update
    sudo apt-get install python3.11-venv -y
    python3.11 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
    ```
4.  **Upload your `credentials.json` file** to the `telegram-calendar-bot` directory on your VM.
5.  **Run the initial authentication**:
    -   Run the bot for the first time to authenticate with Google:
        ```bash
        python3 bot.py
        ```
    -   The bot will print a URL in the console. Copy this URL and open it in your browser.
    -   Log in with the Google account you added as a test user.
    -   Grant the bot permission to access your calendar.
    -   After you complete the flow, a `token.json` file will be created in the bot's directory. This file stores your authentication tokens.
    -   You can now stop the bot with `Ctrl+C`.

### Step 5: Set Up the `systemd` Service

1.  **Create a `.env` file** with your Telegram bot token:
    ```bash
    cp .env.example .env
    nano .env
    ```
    Replace `your_telegram_bot_token_here` with your actual token.
2.  **Edit the `systemd` service file** to use your `.env` file:
    ```bash
    nano telegram-calendar-bot.service
    ```
    Change the `Environment` line to `EnvironmentFile=/home/ubuntu/telegram-calendar-bot/.env`.
3.  **Install and enable the service**:
    ```bash
    sudo cp telegram-calendar-bot.service /etc/systemd/system/
    sudo systemctl daemon-reload
    sudo systemctl enable telegram-calendar-bot
    sudo systemctl start telegram-calendar-bot
    ```
4.  **Check the status of the service**:
    ```bash
    sudo systemctl status telegram-calendar-bot
    ```
    You should see that the service is active and running.

## Usage

-   **Start the bot**: Open Telegram and start a chat with your bot.
-   **Create an event**: Send any message to the bot. This will become the event's description. The bot will then guide you through the rest of the process.
-   **Set your timezone**: Use the `/settimezone` command to set your current timezone (e.g., `America/New_York`).

## Troubleshooting

-   **Bot not responding**: Check the status of the `systemd` service with `sudo systemctl status telegram-calendar-bot`. You can also view the logs with `sudo journalctl -u telegram-calendar-bot -f`.
-   **Google API errors**: Ensure that you have enabled the Google Calendar API and that your `credentials.json` file is correct.
-   **Timezone issues**: Make sure you have set your timezone correctly with the `/settimezone` command.

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

