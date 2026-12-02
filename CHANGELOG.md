# Changelog

E-TAP was built across several hackathons, with separate repos and deployments. The `main` branch is the clean, fully open-source line (v6.0 onward). Earlier versions (v1.0 to v5.1) are kept here as tags and releases: https://github.com/bhavitanand/E-TAP-clean/releases

## v8.3 - Speed and accessibility (Dec 2026)
- The first page now loads about 170 kB of code instead of 1.8 MB (58 kB instead of 537 kB compressed): each screen is downloaded when first opened, and the PDF export code only when a report is exported. A check in CI keeps it that way
- A crash in one screen now shows a message with a way out instead of a blank page, and a screen that fails to download says so and offers a reload
- Screen readers now hear the analysis progress ("Step 3 of 9: ...") and the final verdict, and a failure is announced as an alert

## v8.2 - Trust (Dec 2026)
Hard evidence can no longer be argued down, the weakly tested core modules are now tested (and the tests found four real bugs), and the XGBoost step is documented honestly.
- Fixed: a message signed by a lookalike domain (`evilpaypal.com`) counted as aligned with the real one (`paypal.com`) in the DKIM check
- Fixed: an Outlook `.msg` whose sender is only a name ("Billing Team") had the first word stored as the sender's email address
- Fixed: the SOC assistant could still search, quote and send to the AI model reports that were past their retention
- Fixed: the triage model could take another domain's age (often a link target) as the sender's, making an unresolvable sender look established
- Tests for SPF/DKIM/DMARC evaluation, `.msg` parsing, the database connection and the SOC assistant (each was 10 to 50% covered; now 92 to 100%); the CI coverage floor rises from 74% to 77%
- The XGBoost triage step has a model card (`docs/model-card-xgboost-triage.md`) that says what it does, what it cannot see, and what is still unknown about its training data. The model now loads from XGBoost's own file format, which cannot run code, and retraining records where its data came from
- A set of fixed phishing and normal emails now runs on every push, so a change that makes a known phishing message look safe, or a normal one look dangerous, fails the build and names the message. It is a safety net for changes, not a measure of detection quality
- Hard evidence now sets a minimum risk score the AI step cannot lower: a file flagged by several antivirus engines, an executable disguised as a document, or a macro that launches PowerShell can no longer be scored "safe" because the email's own text asks for it. The report shows when the minimum was applied and why.

## v8.1 - New look, security fixes and housekeeping (Dec 2026)
A new look brought over from the team repository, security fixes, and a round of housekeeping so the project is easier to build, check and run.
- New look: a skippable sea-scene landing animation, day and night themes, a menu that opens on hover, and sign-in and the WhatsApp link on their own Account page
- Deleting every report at once is off unless the server turns it on
- Trusted domains and the retention period belong to a signed-in account instead of being shared by everyone
- An email can no longer replace another report by reusing its Message-ID
- Very large images are no longer decoded, so one small file cannot exhaust the server's memory; the report says the image was not checked
- Genuine brand mail domains such as facebookmail.com are no longer flagged as lookalikes, and digit swaps such as faceb00k.com are
- Common mail providers no longer link unrelated emails into one campaign
- Rate limits count each visitor separately once `TRUSTED_PROXY_HOPS` is set
- Sign-in code tries are counted atomically, and re-analysing a report keeps its sandbox result
- Builds are reproducible: every backend dependency is pinned, the server image installs a lock file and runs as a normal user instead of root, and three known vulnerabilities in an indirect dependency and one in the frontend are fixed
- Automated checks run on every change (tests, linter, vulnerability scan), and dependency updates are proposed weekly
- Every request has an id (the `X-Request-ID` header) that appears in the server log, and unexpected errors return a clean message with that id
- Reports past their retention are hidden at once and deleted by a background sweeper, instead of waiting for the next analysis
- Lint cleanup, and a test that only worked on Python 3.12 now works on the 3.11 the server runs

## v8.0 - WhatsApp bot (Nov 2026)
Check a suspicious message without leaving your chat app.
- WhatsApp bot: forward text, links, images or documents and get a text verdict
- Optional email-code sign-in with "My reports"
- Link your WhatsApp number to your account
- Files up to 25 MB, and a privacy page
- More reliable AI fallback
- Updated documentation

Two-way replies were verified on a Meta test number only.

## v7.0 - Hacktober HackDays, Cloudinary and Notion (Oct 2026)
Built for the "tech for social good" theme. Placed 3rd at Hacktober HackDays 2026.
- Cloudinary image evidence with blurred previews
- Shareable result card
- Paste-a-message analysis for texts that are not emails
- Detection rules expanded to 63
- Live sandbox progress view
- Build journey documented on Notion

## v6.0 - E-TAP Clean (Oct 2026)
A clean, fully open-source restart of the codebase. First version of this line.
- 53 original MIT-licensed detection rules, each with tests
- VMware Workstation support
- MCP server so AI agents can use E-TAP as a tool
- Contributing and security guides

## Earlier versions (team repository)
These predate this repository and are published in the team's original repo, not here. v4.0 and v5.0 bundled third-party rules under the Elastic License v2, which is why this repo restarted with original MIT rules.

- **v5.0 - GitLab hackathon (Oct 2026)** - The sandbox moves into the hosted product: a sandbox agent that pairs your own VM with the website, standard analysis by default with deeper analysis optional, a live analysis timeline and a rebuilt dashboard. [Release](https://github.com/Krish-Anand-dev/E-TAP/releases/tag/v5.0)
- **v4.0 - E-TAP Local, NSUT hackathon (Oct 2026)** - E-TAP running locally with a live Windows sandbox: risky attachments open in a disposable VirtualBox Windows 11 VM, Sysmon records behaviour matched to MITRE ATT&CK rules, the sandbox can only raise a risk score, redesigned report interface. Placed 4th at Shunya Hackathon 2026. [Release](https://github.com/Krish-Anand-dev/E-TAP/releases/tag/v4.0)
- **v3.0 - First E-TAP (Oct 2026)** - The project becomes E-TAP: a React dashboard and a FastAPI forensic backend, with header, authentication and sender checks, static attachment checks, IOC extraction, an experimental Gmail extension and the first hosted deployment. [Release](https://github.com/Krish-Anand-dev/E-TAP/releases/tag/v3.0)
- **v2.0 - PhishGuard (Oct 2026)** - A local-first take for everyday users: one verdict, up to three reasons and one next step, English and Hindi explanations with optional read-aloud, a Technical Mode, and core analysis that runs without API keys. [Release](https://github.com/Krish-Anand-dev/E-TAP/releases/tag/v2.0)
- **v1.0 - Threat Email Platform, SIH start (Aug-Sep 2026)** - Where it began: a team platform for analysing suspicious .eml and .msg files, with header checks, QR and text detection in images, ML triage, VirusTotal and AbuseIPDB lookups, and campaign correlation. [Release](https://github.com/Krish-Anand-dev/E-TAP/releases/tag/v1.0)

Team: Bhavit Anand, Krish Anand, Yashmit Kamal.