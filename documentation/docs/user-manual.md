---
sidebar_position: 3
sidebar_label: User Manual
---

# User's Manual
### Step 1: Git pull the code to a coding program that supports python
### Step 2: Retrieve the discord bot key from discord developer portal and place it in the .env file
- Go to Discord devolper portal and create a bot
- Go to installation and set install contexts to guild install
- Go to Bot and click on reset token. A new token will appear
- Copy the token and add it to the env file in Discord bot token
### Step 3: Retrieve the discord server guild id and and place it in the .env file
(Make sure you are in Developer mode on Discord)
- Go to Discord
- Right click the server you want the bot to be in
- Go to the bottom to copy server info then copy server id
- Go to env file and add it to guild id
### Step 4: Retrieve the gemini ai key from google ai studio and place it in the .env file
- Go to google ai studio and create a api key
- once created go to the env file add it into the gemini api key
### Step 5: Retrieve the grok ai key and place it in the .env file
- Go to grok website and make an account to get the api key
- add api key to the env file in the grok api section
### Step 6: Retrieve openrouter api key and add it to .env file
- Go to Openrouter and make a account to retrieve the api key
- add api key to the env file in the openrouter api section
### Step 7: Start the bot in the terminal and see the results in discord
## Set-Up and Usage
The bot is activated via a slash command: /search where it then prompts the user for a query. On the dev side of things, the discord bot simply needs to have guild install active on the Discord Dev Portal where bots are made, and to have the following registered:
- Scopes: bot, applications.commands
- Permissions: embbed links, messages