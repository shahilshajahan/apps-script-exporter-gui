# Apps Script Exporter GUI

> **Export Apps Script. No CLI Required.**

A sleek, **100% read-only** cross-platform desktop application to browse, organize, split, and export your **Google Apps Script** projects (`.js`/`.gs`, `.html`, `.json`) locally as clean folders or ZIP archives — **without needing Node.js, terminal commands, or `clasp` setup**.

![Python](https://img.shields.io/badge/Python-3.10%2B-3670A0?style=flat&logo=python&logoColor=ffdd54)
![PySide6](https://img.shields.io/badge/GUI-PySide6%20(Qt6)-41CD52?style=flat&logo=qt&logoColor=white)
![Platforms](https://img.shields.io/badge/Platforms-Windows%20%7C%20macOS%20%7C%20Linux-2563eb?style=flat)
![License](https://img.shields.io/badge/License-PolyForm%20Noncommercial%201.0.0-f59e0b?style=flat)

---

## ✨ Key Features

- **100% Read-Only & Privacy-First:** Only reads and downloads your Apps Script code — never edits, pushes, overwrites, or deletes any project in your Google account.
- **Direct Native Google API (No Node.js / `clasp` Needed):** Sign in directly with your own free Google Cloud Desktop OAuth `credentials.json` using secure PKCE authentication (with an optional `clasp` CLI fallback mode in Settings).
- **Automatic Session Cleanup:** Signing out or switching modes automatically removes your saved `credentials.json`, OAuth token, and local script cache from your PC.
- **Project Browser, Multi-Select & Live Search:** Browse standalone scripts, search instantly, sort by updated date or name, optionally reveal/copy Project Script IDs, and select multiple projects via checkboxes or `Ctrl+Click`.
- **Multi-Project Batch Export:** Export multiple Apps Script projects in one go — configure files, format conversions, and JS splits independently per project (or apply one format to all), then save as individual project folders or one combined ZIP archive.
- **Bound Scripts Importer (Google Sheets, Docs, Forms & Slides):** Built-in 3-step read-only helper to import container-bound Apps Script projects that Google's standard Drive API hides.
- **Direct Script ID / URL Support:** Paste any Apps Script ID or `script.google.com` URL to fetch its title and export immediately.
- **Smart Function-Aware Code Splitting:** Split large `.js`/`.gs` files into 2, 3, 5, 10, or custom parts along clean top-level function/class boundaries — never cutting mid-function.
- **Flexible Output & Format Conversion:**
  - Export as a neatly named **Folder** (auto-numbered to prevent overwrites) or a single **ZIP archive**.
  - Keep original extensions (`.js`/`.html`/`.json`) or convert all/selected file types to `.txt` (ideal for documentation and AI code reviews).
- **Built-in Step-by-Step Setup Guide:** Visual 7-step interactive Google Cloud setup guide inside the app, plus an optional Gemini API updater if Google Cloud menus change in the future.
- **Modern Desktop Experience:** Dark & Light themes, Single Window Mode, live progress bar with instant Stop/Cancel, and collapsible Live Console log.

---

## 📥 Download & Run

Download the latest ready-to-use build for your operating system from the **[Releases](../../releases)** page:

| Operating System | File | How to Run |
| :--- | :--- | :--- |
| **Windows (x64 — Intel / AMD)** | `AppsScriptExporterGUI.exe` | Double-click to launch directly (no Python installation needed). |
| **Windows (ARM64 — Snapdragon / Surface)** | `AppsScriptExporterGUI-ARM64.exe` | Double-click to launch directly on ARM64 Windows PCs. |
| **macOS** | `AppsScriptExporterGUI-macOS.zip` | Unzip `Apps Script Exporter GUI.app`, then **Right-click → Open → Open** on first launch. |
| **Linux (x64)** | `AppsScriptExporterGUI.AppImage` | Run `chmod +x AppsScriptExporterGUI.AppImage`, then double-click or run `./AppsScriptExporterGUI.AppImage`. |

> ### 🛡️ Security & Antivirus Disclaimer (Important)
> - Because this is a free, open-source project without a paid code-signing certificate, **Windows SmartScreen / Windows Defender** or **macOS Gatekeeper** may show an *"Unknown publisher"* or false-positive warning on first launch.
> - **100% Transparent Builds:** Every Windows, macOS, and Linux release binary is compiled automatically by **GitHub Actions** directly from the public `exporter_gui.py` source code in this repository — you can inspect both the source code and the build logs in the **Actions** tab.
> - **How to proceed safely:**
>   - Feel free to scan the downloaded file on **[VirusTotal](https://www.virustotal.com/)** or inspect `exporter_gui.py` yourself.
>   - **Windows:** On SmartScreen, click **More info → Run anyway** (if Windows Defender flags the file, add an exclusion for the app folder or run directly from Python source below).
>   - **macOS:** On first launch, **Right-click** the app → **Open** → **Open** (or go to *System Settings → Privacy & Security → Open Anyway*).

---

## 🐍 Run Directly from Python Source (Windows / macOS / Linux)

Prefer running directly from source instead of a packaged binary? Only **one** external dependency (`PySide6`) is required:

```bash
# 1. Clone or download this repository
git clone https://github.com/shahilshajahan/apps-script-exporter-gui.git
cd apps-script-exporter-gui

# 2. Install PySide6
pip install -r requirements.txt

# 3. Launch the app
python exporter_gui.py
```

---

## ⚙️ Quick First-Time Setup (~3 Minutes, 100% Free)

1. Launch **Apps Script Exporter GUI** and click **Settings → Step-by-Step Guide** (or simply click **Sign In**).
2. Follow the built-in 7-step visual guide to enable the free **Google Apps Script API** & **Google Drive API** in your own Google Cloud project, add your Gmail under **Test users**, and download your Desktop OAuth `credentials.json`.
3. Click **Load credentials.json** and sign in with Google.
4. *(Normal Developer Mode notice)* Since you are using your own personal Google Cloud project in Testing Mode, Google will display a standard *"Google hasn't verified this app"* notice — click **Continue** (or **Advanced → Go to [Your App Name] (unsafe)**) to authorize read-only access.

---

## 🔒 Privacy & Local Storage

- **No external servers, telemetry, or analytics:** All communication happens strictly between your computer and Google's official APIs.
- Local app configuration and temporary session data are stored only on your machine:
  - **Windows:** `%LOCALAPPDATA%\AppsScriptExporter\`
  - **macOS:** `~/Library/Application Support/AppsScriptExporter/`
  - **Linux:** `~/.local/share/AppsScriptExporter/`
- Clicking **Logout** automatically deletes your stored `oauth_client.json`, `oauth_token.json`, and local script cache.

---

<h2>About me:</h2> <h1 align="center"><a href="https://git.io/typing-svg"><img src="https://readme-typing-svg.demolab.com?font=Dubai&size=22&pause=1000&color=00F7D3&background=FFFFFF00&center=true&vCenter=true&width=435&lines=Hi%2C+I+am+Shahil+Shajahan" alt="Typing SVG" /></a></h1>

<h3 align="center">🚀 Open-Source & Freelance Developer | Turning Ideas into Tools</h3>

<h4 align="center">💡 Passionate about building practical, smart, and user-friendly solutions.</h4>

<h3 align="center">
  With a foundation in tech and a love for problem-solving, Currently learning Windows app development, building automation with Google Apps Script, and experimenting with new ways to make technology more useful.<br><br>
  
  🛠️ From simple productivity tools to efficient desktop utilities, I enjoy crafting solutions that just work.<br>
  🌐 Open source is my playground — I believe in sharing knowledge and collaborating to create better tech for everyone.<br>
  📚 Always learning, always improving — because great software is built on curiosity and persistence.
</h3>

<h3 align="center">
  Let’s build something awesome together — one project at a time. 🤝
</h3>

<h2 align="center">#TechEnthusiast</h2>

<p align="center">
  <img src="https://komarev.com/ghpvc/?username=shahilshajahan&color=brightgreen" alt="Profile Views" width="160">
</p>

<img align="right" alt="UPI QR Code" width="300" src="https://i.postimg.cc/76Qy1pmX/PHONEPEUPI.png">

<table border="0" cellspacing="0" cellpadding="0">
  <tr>
    <td valign="top">
      <h3 align="left">Connect with me:</h3>
      <p align="left">
        <a href="https://www.linkedin.com/in/shahilshajahan/" target="_blank" rel="noreferrer">
          <picture>
            <source media="(prefers-color-scheme: dark)" srcset="https://i.postimg.cc/02ZQ9ft7/linkedin-dark.png" />
            <source media="(prefers-color-scheme: light)" srcset="https://i.postimg.cc/XvKFcFjL/linkedin.png" />
            <img src="https://i.postimg.cc/XvKFcFjL/linkedin.png" width="35" height="auto" />
          </picture>
        </a>
        &nbsp;
        <a href="https://github.com/shahilshajahan" target="_blank" rel="noreferrer">
          <picture>
            <source media="(prefers-color-scheme: dark)" srcset="https://i.postimg.cc/Bn6vbKyk/github-dark.png" />
            <source media="(prefers-color-scheme: light)" srcset="https://i.postimg.cc/LsFL1vph/github.png" />
            <img src="https://i.postimg.cc/LsFL1vph/github.png" width="32" height="32" />
          </picture>
        </a>
      </p>
    </td>
  </tr>
</table>

### 🤝 Support My Open Source Work

I build and maintain free, open-source software to solve real-world problems.
If you find my projects useful, you can support future development here:

<div align="left" style="display: flex; gap: 10px; justify-content: center; flex-wrap: wrap;">
  <a href="https://ko-fi.com/shahilshajahan">
    <img src="https://i.postimg.cc/SKLqz7BH/kofi.png" height="50" width="auto" alt="Support on Ko-fi" />
  </a>
  <a href="https://buymeacoffee.com/shahils">
    <img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" height="50" width="210" alt="Buy Me a Coffee" />
  </a>
  <a href="https://paypal.me/MohamedShahil">
    <img src="https://i.postimg.cc/d3WThfdv/paypal.png" height="55" width="auto" alt="PayPal" />
  </a>
</div>

- ☕ Ko-fi → https://ko-fi.com/shahilshajahan
- 💛 Buy Me a Coffee → https://buymeacoffee.com/shahils
- 💙 PayPal → https://paypal.me/MohamedShahil

Your support helps me dedicate more time to developing and maintaining open-source projects. Thank you! ❤️

<p>
</p>

# 💻 Tech Stack:
![C](https://img.shields.io/badge/c-%2300599C.svg?style=flat&logo=c&logoColor=white) ![C++](https://img.shields.io/badge/c++-%2300599C.svg?style=flat&logo=c%2B%2B&logoColor=white) ![Windows Terminal](https://img.shields.io/badge/Windows%20Terminal-%234D4D4D.svg?style=flat&logo=windows-terminal&logoColor=white) ![Python](https://img.shields.io/badge/python-3670A0?style=flat&logo=python&logoColor=ffdd54) ![PowerShell](https://img.shields.io/badge/PowerShell-%235391FE.svg?style=flat&logo=powershell&logoColor=white) ![Markdown](https://img.shields.io/badge/markdown-%23000000.svg?style=flat&logo=markdown&logoColor=white) ![JavaScript](https://img.shields.io/badge/javascript-%23323330.svg?style=flat&logo=javascript&logoColor=%23F7DF1E) ![HTML5](https://img.shields.io/badge/html5-%23E34F26.svg?style=flat&logo=html5&logoColor=white) ![Java](https://img.shields.io/badge/java-%23ED8B00.svg?style=flat&logo=openjdk&logoColor=white) ![Adobe Audition](https://img.shields.io/badge/Adobe%20Audition-9999FF.svg?style=flat&logo=Adobe%20Audition&logoColor=white) ![Adobe Photoshop](https://img.shields.io/badge/adobe%20photoshop-%2331A8FF.svg?style=flat&logo=adobe%20photoshop&logoColor=white) ![Canva](https://img.shields.io/badge/Canva-%2300C4CC.svg?style=flat&logo=Canva&logoColor=white) ![GitHub](https://img.shields.io/badge/github-%23121011.svg?style=flat&logo=github&logoColor=white) ![Git](https://img.shields.io/badge/git-%23F05033.svg?style=flat&logo=git&logoColor=white) ![Arduino](https://img.shields.io/badge/-Arduino-00979D?style=flat&logo=Arduino&logoColor=white) ![OpenSea](https://img.shields.io/badge/OpenSea-%232081E2.svg?style=flat&logo=opensea&logoColor=white) ![Power Bi](https://img.shields.io/badge/power_bi-F2C811?style=flat&logo=powerbi&logoColor=black) ![Tampermonkey](https://img.shields.io/badge/tampermonkey-%2300485B.svg?style=flat&logo=tampermonkey&logoColor=white) ![TOR](https://img.shields.io/badge/tor-%237E4798.svg?style=flat&logo=tor-project&logoColor=white)

---

## 📜 License

This project is licensed under the **PolyForm Noncommercial License 1.0.0** (`PolyForm-Noncommercial-1.0.0`).

- **Free for personal, educational, hobby, and noncommercial use** with attribution (`Copyright (c) 2026 Shahil Shajahan`).
- **Commercial use** (business operations, paid client services, SaaS hosting, or commercial resale) is **prohibited without prior written permission** from the author.
- See the [LICENSE.txt](LICENSE.txt) file or [polyformproject.org/licenses/noncommercial/1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/) for full terms.
