# TWENTY: Vice Edition

Walk through ten neon-noir districts, find each district's Informant, and identify a secret before you run out of moves. Play the campaign in order or start a standalone mystery in Quick Play. Accounts, games, and campaign progress are saved locally.

## Install and play

Download your installer and its SHA-256 checksum from [GitHub Release v1.0.3](https://github.com/eydditt/twenty-vice-edition/releases/tag/v1.0.3).

- **Windows 10/11 (64-bit):** `TWENTY-Vice-Setup-1.0.3.exe`
- **Ubuntu 22.04+/Debian 12+ (64-bit):** `TWENTY-Vice-1.0.3.deb`

1. Download the installer for your operating system from Releases.
2. On Windows, run the installer and follow the prompts. Because the installer is unsigned, SmartScreen may appear. After checking that the file and SHA-256 checksum came from this repository's release, choose **More info**, then **Run anyway**. On Linux, open the downloaded `.deb` package and select **Install**.
3. Open **TWENTY: Vice Edition** from the desktop, Start menu, or applications menu. The launcher opens your default browser. Keep the launcher window open while playing.
4. Select **Continue with Practice Mode**, create a local account, then sign in and choose **Campaign** or **Quick Play**. Practice Mode works offline from first launch without an API key.
5. To enable **AI Host**, open **Settings → OpenAI and password recovery**, enter your own OpenAI API key, select **Test key**, then **Save and play**. The default model is GPT-6 Luna. [Get an OpenAI API key](https://platform.openai.com/api-keys).

![TWENTY first-run setup with a Continue with Practice Mode button and optional OpenAI settings](docs/first-run-setup.png)

**AI Host** requires internet access, a valid OpenAI API key, and available API credits. **Test key**, AI questions, and AI hints can incur API charges. A credit refusal shows a message and leaves the move available. **Practice Mode** uses the local catalog and makes no OpenAI requests. Its answers can be unclear when the catalog lacks evidence.

The measured average cost per game is pending the required 20-game benchmark; the available API credits are exhausted. Measured latency and cost projections from that benchmark are pending as well. [Submission checklist](SUBMISSION_CHECKLIST.md)

## Assignment features

The implementation maps directly to the requirements in the assignment:

- **Nuxt 4 frontend connected to the backend:** the player interface is in `frontend/`; its same-origin `/api` proxy connects to the FastAPI service in `backend/`.
- **Account and password flows:** registration, login, logout, forgot-password, and reset-password pages and API routes are included. Passwords are stored as Argon2 hashes. Email-based recovery is optional and configured by the player.
- **Unique in-game player ID:** each account receives an immutable UUID primary key, displayed in the player profile. Email addresses and usernames are unique without regard to letter case.
- **Persistent game state:** game history, move state, and campaign progress are stored in the database. Source development supports PostgreSQL; the standalone player build uses an embedded SQLite database.
- **Leaderboard:** authenticated players can view ranked results, wins, losses, win rate, and move statistics.
- **Profile management:** players can update their username and change their password.
- **Optional effects:** the game includes 3D district scenes with a Canvas fallback, movement and character animations, sound, victory/defeat effects, and a ten-district campaign.

See [SUBMISSION_CHECKLIST.md](SUBMISSION_CHECKLIST.md) for the requirement-to-code map and verification status.

## Rules and controls

- Ask yes/no questions to narrow down one of 40 secrets across eight categories. The Host can answer **yes**, **no**, **sometimes**, or **unclear**.
- Questions, guesses, and the hint each spend one of your 20 moves. One hint unlocks after move 10. You can still win by guessing correctly on move 20. An incorrect last move ends the game and reveals the answer.
- A campaign win unlocks the next district. A loss lets you retry the same district. Win the tenth mission to earn **Vice Legend**.
- Move with **WASD** or the **arrow keys**. Press **X** near the Informant to talk, **Z** to leave a conversation, **F** to toggle fullscreen, and **Esc** to pause. Touch controls are available on phones. Quick Play opens the conversation directly.

## Password recovery

Select **Skip email** if you do not want password recovery. The game remains playable. To enable recovery, open **Settings → OpenAI and password recovery**. If prompted, use **Open Settings** in the launcher window. Enter your sending email and a provider app password, then use **Test email**. Gmail, Outlook, Yahoo, and custom encrypted SMTP are available. Provider support for app passwords and SMTP authentication varies. Open the reset link on the computer running TWENTY while its launcher is open. Request a new link from the current launcher address if the port has changed.

## Data and uninstallation

| Platform | Settings and preferences | Accounts and saves |
|---|---|---|
| Windows | `%APPDATA%\TWENTY-Vice\` | `%LOCALAPPDATA%\TWENTY-Vice\data\` |
| Linux | `${XDG_CONFIG_HOME:-~/.config}/twenty-vice/` | `${XDG_DATA_HOME:-~/.local/share}/twenty-vice/` |

Upgrades preserve these folders. On Windows, uninstall through **Installed apps** and leave **remove player data** set to **No** to keep your accounts, saves, and settings. On Linux, use your package manager to remove **twenty-vice**. If you also want your data removed, close the running launcher and choose its **Remove player data** application menu action before uninstalling.

## Troubleshooting

- **The page did not open.** Use **Open game** in the launcher or enter the displayed address in your browser.
- **Port 8401 is occupied.** The launcher picks another free local port and opens the correct page.
- **OpenAI rejected my key or model.** Open local setup from Settings, verify that the key and model have access and billing, then test and save again.
- **The city runs slowly.** Choose **Low** graphics in Settings. The illustrated fallback still supports walking and the full campaign.
- **I forgot a password and email is off.** Open local setup from the launcher to configure mail. Then request a new link from Sign in.

## Developer and submission documentation

- [DEVELOPING.md](DEVELOPING.md) — source setup, tests, native installer builds, benchmark, and release process.
- [ARCHITECTURE.md](ARCHITECTURE.md) — source and installed request/data flow.
- [SUBMISSION_CHECKLIST.md](SUBMISSION_CHECKLIST.md) — how the implementation maps to the assignment.
