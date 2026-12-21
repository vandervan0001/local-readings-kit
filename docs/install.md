# Install Local Readings Kit without a terminal

[Français](installation.md) · [Main guide](../README.en.md)

Open [GitHub Releases](https://github.com/vandervan0001/local-readings-kit/releases). Under **Assets** for version 0.3.0, look for the file for your system. If the file is missing, that installer is unavailable for this release. The **Source code** archives contain files you run from a terminal.

## Mac with Apple silicon

The Mac build includes Python. Its Developer ID signature was verified. [Gatekeeper](https://support.apple.com/guide/security/gatekeeper-and-runtime-protection-sec5599b66df/web) rejected the package without Apple notarization. The Mac download is unavailable. You can still [start from source](../README.en.md#manual-setup-from-source) with Python.

## Windows x64

1. Open `Local-Readings-Kit-0.3.0-windows-x64-setup.exe`. The installer is unsigned. If [Windows blocks the file](https://learn.microsoft.com/windows/apps/package-and-deploy/smartscreen-reputation), stop the installation.
2. Choose **English** and follow the instructions. The installer includes Python and runs without administrator privileges.
3. Launch **Local Readings Kit** from the desktop shortcut.

## Debian 12 or later and Ubuntu 24.04

Use a computer with a desktop environment and a graphical `.deb` package manager. Connect to the internet if you need to install Python 3.11 or later, `python3-tk` or `xdg-utils`.

1. Open `local-readings-kit_0.3.0_all.deb` in the package manager.
2. Click **Install** and accept the required dependencies.
3. Open **Local Readings Kit** from the applications menu.

## See your first reading

Keep the small app window open to collect readings. The dashboard opens in your browser at a local address on `127.0.0.1`. The port can change each time you start the app. To reopen the tab, click **Open dashboard**.

In **New device**, choose **Simulator** and click **Continue**. Keep the default values. Click **Test reading**, then **Save**. A card shows the workshop’s simulated temperature. For hardware, follow [the steps for your device](setup.md#add-a-physical-device) in the tab you already have open.

In the small window, click **Back up** and choose an unused filename. **Quit** stops collection. The kit leaves no service running after you quit the app.

## Find your data

Click **Data folder** to find `installation.sqlite3`, which holds your settings and readings. Data from earlier versions you ran in a terminal stays in its original location.

| System | Folder |
| --- | --- |
| macOS | `~/Library/Application Support/Local Readings Kit` |
| Windows | `%LOCALAPPDATA%\Local Readings Kit` |
| Linux | `~/.local/share/local-readings-kit` by default, or `$XDG_DATA_HOME/local-readings-kit` if the variable specifies an absolute path |

### Restore a kit backup

1. Click **Data folder** and leave it open. Click **Quit** in the kit.
2. Go up one level in the file manager. Rename the entire data folder by adding `-old`. Keep all its files together.
3. Create an empty folder with the original name. Copy your own setup backup into it. Name the copy `installation.sqlite3` and check the extension.
4. Reopen the kit and check the points and history. Collection resumes at the saved addresses. To go back, quit, rename the new folder and give the original folder its old name.
