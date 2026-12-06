
# TWENTY: Vice Edition

Walk through ten neon-noir districts, find each district's Informant, and identify a secret before you run out of moves. Play the campaign in order or start a standalone mystery in Quick Play. Games, accounts and progress are saved on your computer.

## Install and play

The download links become usable once the private release is published.

1. Open the [GitHub Releases page](https://github.com/eydditt/twenty-vice-edition/releases) and download **TWENTY-Vice-Setup-1.0.0.exe** for Windows 10 or 11 (64-bit), or **TWENTY-Vice-1.0.0.deb** for Ubuntu 22.04+ or Debian 12+ (64-bit). The private repository requires an invitation.
2. On Windows, run the installer and follow the prompts. The unsigned installer can trigger SmartScreen. After confirming it came from this release and checking its SHA-256 against the release checksum, choose **More info**, then **Run anyway**. On Linux, double-click the package and select **Install** in your package installer.
3. Open **TWENTY: Vice Edition** from the desktop, Start menu or applications menu. The launcher opens your default browser. Keep the launcher window open while playing.
4. On first run, paste your own OpenAI key, select **Test key**, then **Save and play**. Leave the default GPT-6 Luna model or choose a supported chat model in **Advanced model settings**. [Get an OpenAI API key](https://platform.openai.com/api-keys)
5. Create an account, sign in, and choose **Campaign** or **Quick Play**.

![TWENTY first-run setup with the masked OpenAI key field, Test key button and optional email settings](docs/first-run-setup.png)

**AI Host** bills questions and hints to your OpenAI account. **Test key** also makes one small request. The measured average per game is pending the required 20-game benchmark. **Practice Mode** answers offline after setup and incurs no model charges. Its catalog-based answers can be unclear when a question has no supported answer.

## Rules and controls

- Ask yes/no questions to narrow down one of 40 secrets across eight categories. The Host can answer **yes**, **no**, **sometimes**, or **unclear**.
- Questions, guesses, and the hint each spend one of your 20 moves. One hint unlocks after move 10. You can still win by guessing correctly on move 20. An incorrect last move ends the game and reveals the answer.
- A campaign win unlocks the next district. A loss lets you retry the same district. Win the tenth mission to earn **Vice Legend**.
- Move with **WASD** or the **arrow keys**. Press **X** near the Informant to talk, **Z** to leave a conversation, **F** to toggle fullscreen and **Esc** to pause. Touch controls are available on phones. Quick Play opens the conversation directly.

## Password recovery

Select **Skip email** if you do not want password recovery. The game remains playable. To enable recovery, open **Settings → OpenAI and password recovery**. If prompted, use **Open Settings** in the launcher window. Enter your sending email and a provider app password, then use **Test email**. Gmail, Outlook, Yahoo and custom encrypted SMTP are available. Provider support for app passwords and SMTP authentication varies. Open the reset link on the computer running TWENTY while its launcher is open. Request a new link from the current launcher address if the port has changed.

## Data and uninstallation

| Platform | Settings and preferences | Accounts and saves |
|---|---|---|
| Windows | `%APPDATA%\TWENTY-Vice\` | `%LOCALAPPDATA%\TWENTY-Vice\data\` |
| Linux | `${XDG_CONFIG_HOME:-~/.config}/twenty-vice/` | `${XDG_DATA_HOME:-~/.local/share}/twenty-vice/` |

Upgrades preserve these folders. On Windows, uninstall through **Installed apps** and leave **remove player data** set to **No** to keep your accounts, saves and settings. On Linux, use your package manager to remove **twenty-vice**. If you also want your data removed, close the running launcher and choose its **Remove player data** application menu action before uninstalling.

## Troubleshooting

- **The page did not open.** Use **Open game** in the launcher or enter the displayed address in your browser.
- **Port 8401 is occupied.** The launcher picks another free local port and opens the correct page.
- **OpenAI rejected my key or model.** Open local setup from Settings, verify that the key and model have access and billing, then test and save again.
- **The city runs slowly.** Choose **Low** graphics in Settings. The illustrated fallback still supports walking and the full campaign.
- **I forgot a password and email is off.** Open local setup from the launcher to configure mail. Then request a new link from Sign in.

See [DEVELOPING.md](DEVELOPING.md) to work on the source and [ARCHITECTURE.md](ARCHITECTURE.md) for request and data flow.
