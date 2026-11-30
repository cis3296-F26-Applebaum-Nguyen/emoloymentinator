---
sidebar_position: 3
sidebar_label: User Manual
---

# User's Manual
- Step 1: Git pull the code to coding program that supports python
- Step 2: Retrieve the discord bot key from discord developer hub and place it in the .env file
- Step 3: Retrieve the discord server guild id and and place it in the .env file
- Step 4: Retrieve the gemini ai key from google ai studio and place it in the .env file
- Step 5: Start the bot in the terminal and see the results in discord

## Set-Up and Usage
The bot is activated via a slash command: /search where it then prompts the user for a query. On the dev side of things, the discord bot simply needs to have guild install active on the Discord Dev Portal where bots are made, and to have the following registered:
- Scopes: bot, applications.commands
- Permissions: embbed links, messages