# E-TAP Documentation

A copy of the team's [Notion documentation page](https://classy-particle-fa3.notion.site/E-TAP-Documentation-4262ec83607681e5b3e7c3d2e7069d4e), with links changed to this repository and its deployment. Version numbers, counts and test totals are as the page had them when copied; [CHANGELOG.md](../CHANGELOG.md) covers later releases.

**Is that message safe?** E-TAP checks a suspicious email or message the way a security analyst would, then says in plain words how risky it is, why, and what to do next.

> E-TAP helps you decide. It is not an oracle: a check that is missing or failed is reported as **unknown**, never as **safe**.

### Links

| What | Where |
|---|---|
| Website | [etap-phish.vercel.app](https://etap-phish.vercel.app) |
| Backend health | [etap-clean-backend.onrender.com/health](https://etap-clean-backend.onrender.com/health) |
| API reference | [etap-clean-backend.onrender.com/docs](https://etap-clean-backend.onrender.com/docs) |
| Source code | [github.com/bhavitanand/E-TAP-clean](https://github.com/bhavitanand/E-TAP-clean) |
| Releases | [GitHub releases](https://github.com/bhavitanand/E-TAP-clean/releases) |
| Technical reference | [CONTEXT.md](https://github.com/bhavitanand/E-TAP-clean/blob/main/CONTEXT.md) |
| Privacy policy | [privacy.html](https://etap-phish.vercel.app/privacy.html) |

### Ways to check something

| Way in | What you give it | What is checked |
|---|---|---|
| Upload | an .eml or .msg file | everything |
| Gmail extension | one click on an opened email | the original email with its headers and attachments, or the visible text |
| Paste a message | the text of an SMS or chat, plus up to 5 files (15 MB in total) | links, QR codes, text in images, attachments, reputation and AI. There are no email headers, so sender checks add nothing |
| WhatsApp | a forwarded message, link, image or document (up to 5 files, 25 MB) | links, QR codes, text in images, attachments, reputation and AI, all without opening any file |

#### WhatsApp today

- Sign in on the website, link your number once with the code shown there, then forward messages to the bot.
- The result appears under **My reports** on the website.
- In preview, for approved test numbers.
- Limit: 10 messages an hour per number. A linked number is stored only as a keyed hash.

### How it works

#### 1. The whole journey

```mermaid
flowchart TD
    U["Upload .eml or .msg"] --> PARSE["Read the message<br/>real file type, personal data masked"]
    G["Gmail extension"] --> PARSE
    P["Pasted message"] --> PACK["Packaged as a message<br/>no email headers"]
    W["WhatsApp forward"] --> HOOK["Signed webhook<br/>media downloaded"]
    HOOK --> PACK
    PACK --> PARSE
    PARSE --> HQ{"Email headers?"}
    HQ -->|Yes| HDR["Sender and header checks"]
    HQ -->|No| SKIP["Sender checks skipped<br/>add nothing to the score"]
    PARSE --> FILES["Attachments, links, QR codes, images"]
    HDR --> IOC["Indicators<br/>IPs, domains, URLs, file hashes"]
    FILES --> IOC
    IOC --> REP["Reputation<br/>VirusTotal, AbuseIPDB, WHOIS"]
    REP --> HIST["Past emails and campaigns<br/>risk spread over a graph"]
    HIST --> TRI["XGBoost triage<br/>email files only"]
    TRI --> AI["Gemini review<br/>MITRE ATT&CK"]
    HIST -.->|"pasted or forwarded"| AI
    AI --> VER["Verdict and score"]
    VER --> REPORT["Report: why, what to do, evidence"]
    REPORT --> CARD["Share card"]
    REPORT --> MINE["Linked WhatsApp number:<br/>shown under My reports"]
    REPORT -.->|"optional"| REPLY["WhatsApp reply in text"]
```

#### 2. What is checked in each part

```mermaid
flowchart LR
    IN["Email file or Gmail"] --> P["Parse"]
    MSG["Pasted or WhatsApp message"] --> P
    P --> H["Headers<br/>email only"]
    P --> A["Attachments"]
    P --> B["Message text and links"]
    H --> H1["SPF, DKIM, DMARC"]
    H --> H2["Route through mail servers"]
    H --> H3["Lookalike domain, impersonation,<br/>reply-to mismatch"]
    A --> A1["Hash and VirusTotal lookup"]
    A --> A2["Real type vs claimed type,<br/>double extensions"]
    A --> A3["Macros in Office files"]
    A --> A4["Images: QR codes, text, blurred preview"]
    B --> B1["Link text vs real destination<br/>links are never opened"]
    H1 --> F["Findings"]
    H2 --> F
    H3 --> F
    A1 --> F
    A2 --> F
    A3 --> F
    A4 --> F
    B1 --> F
    F --> R["Verdict with reasons"]
```

#### 3. Deeper attachment analysis

Optional, from the website or Gmail only. Attachments are opened inside a Windows virtual machine **you own** (VirtualBox or VMware Workstation).

```mermaid
flowchart TD
    S1{"Deeper analysis chosen?"} -->|No| N1["Standard analysis only"]
    S1 -->|Yes| S2{"Sandbox online and a file it can open?"}
    S2 -->|No| N2["Say why before anything starts"]
    S2 -->|Yes| Q["Queue only the attachment"]
    Q --> AG["Your agent picks it up<br/>outbound requests only"]
    subgraph PC["On your own PC"]
        AG --> V1["Restore the clean snapshot"]
        V1 --> V2["Open the attachment"]
        V2 --> V3["Record Sysmon and Defender events"]
        V3 --> V4["Keep only that file's events"]
        V4 --> V5["Restore the snapshot again"]
    end
    V5 --> RULES["63 behaviour rules mapped to MITRE ATT&CK"]
    RULES --> M{"Rule matched?"}
    M -->|Yes| R1["Score raised: at least 65,<br/>85 for a strong rule"]
    M -->|No| R2["Score unchanged: seeing nothing<br/>is not proof of safety"]
```

To set it up: choose **Deeper**, download the agent, extract the zip, run `start-agent.cmd`, then type its pairing code on the website.

### What you get

- A risk score from 0 to 100 with one of five verdicts, the reasons, and what to do next.
- A dashboard, searchable reports, and the route an email took drawn on a map.
- Image previews that stay blurred until you choose to look.
- A share card that carries no message content and never says "safe".
- An assistant that answers questions about a report, and PDF or JSON export.
- Trusted domains, which lower risk only when SPF, DKIM and DMARC all pass.
- Optional sign-in with an emailed code. Checking never requires it.
- A day and night sea theme that follows your clock, with a switch.

### Where data comes from and goes

| Service | Used for | What is sent |
|---|---|---|
| VirusTotal | Is a link or file known to be bad? | URLs (trimmed if they carry secrets) and file hashes |
| AbuseIPDB | Reputation of IP addresses | public IP addresses |
| WHOIS | Age of a domain | domain names |
| ip-api | Where mail servers are | public IP addresses |
| Google Gemini | Reading the content | a privacy-reduced copy of the evidence |
| Cloudinary | Image previews and the share card | image attachments only; the card holds only the verdict |
| MongoDB Atlas | Storing reports | the analysis results |
| Brevo | Sign-in codes | your email address |
| Meta WhatsApp Cloud API | Receiving forwards | the messages you send to the bot |

### Run it yourself

You need Python 3.11 and Node.js 22.12 or newer.

```bash
cp .env.example .env          # set USE_FAKE_DB=1 to try it with no setup
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend && python -m uvicorn app:app --host 127.0.0.1 --port 5000
```

```bash
cd frontend && npm ci && npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). Live lookups need your own VirusTotal, AbuseIPDB and Gemini keys and `THREAT_INTEL_LIVE=1`.

**Hosting:** Vercel (website), Render with Docker (backend), MongoDB Atlas (database), UptimeRobot (keeps the free backend awake).

### Built with

| Area | Tools |
|---|---|
| Backend | Python, FastAPI, Uvicorn, Pydantic |
| Website | React 18, Vite, Leaflet, Recharts |
| File and email analysis | extract-msg, oletools, Tesseract, pyzbar, OpenCV, Pillow |
| Machine learning and AI | XGBoost, scikit-learn, graph risk propagation, Google Gemini with an offline fallback |
| Sandbox | VirtualBox or VMware, Sysmon, Windows Defender events |
| Extension | Chrome Manifest V3 |

### Version by version

#### The journey at a glance

| Version | When | The big step | API routes | Test functions | Sandbox rules |
|---|---|---|---|---|---|
| v1 Threat Email Platform | 27 Aug to 15 Sep | the forensic pipeline | 4 | 30 | none |
| v2 PhishGuard | 17 Oct | local-first checks for everyday people | local app | 46 | none |
| v3 First E-TAP | 17 Oct | a name, a deployment, one-command start | 4 | 30 | none |
| v4 E-TAP Local | 17 to 20 Oct | attachments opened in a virtual machine, a rebuilt product | 24 | 172 | 36 |
| v5 GitLab hackathon | 17 to 25 Oct | the sandbox moves to the user's own PC | 35 | 208 | 36 |
| v6 E-TAP Clean | 30 Oct | original rules, VMware, AI-agent access | 35 | 276 | 53 |
| v7 Cloudinary and Notion | 25 to 31 Oct | image evidence, share card, pasted messages | 35 | 299 | 63 |
| v8 WhatsApp bot | 30 Oct to now | WhatsApp, sign-in, a new identity | 44 | 429 | 63 |

#### v1: Threat Email Platform, SIH start

**27 Aug to 15 Sep** · [Release v1.0](https://github.com/bhavitanand/E-TAP-clean/releases/tag/v1.0)

The foundation: a forensic pipeline that takes an email file apart stage by stage and a dashboard that shows what was found.

**Reading and checking an email**

- One parser for .eml, .msg and bulk CSV datasets, with personal data masked, including India-specific formats such as Aadhaar and PAN.
- Header forensics: SPF, DKIM and DMARC results, the chain of mail servers, and lookalike brand domains.
- Attachment forensics: file signatures, hashes, Office macro analysis, QR codes and text read from images (OpenCV, PyZbar, Tesseract).
- A large extractor for indicators: IP addresses, domains, links and file hashes.

**Judging it**

- A local XGBoost model that triages from six metadata features.
- Reputation from AbuseIPDB, VirusTotal and WHOIS.
- Campaign correlation in MongoDB and a threat graph that spreads risk between related emails.
- Gemini analysis mapped to MITRE ATT&CK, with an offline fallback.

**Using it**

- A React dashboard with a risk gauge, map, graph, indicator tables and PDF export.
- An assistant that answers questions about one report or all stored reports (retrieval with 384-dimension embeddings).
- A first Chrome extension, report links that open directly, and a Docker image for hosting.

#### v2: PhishGuard, local checks

**17 Oct** · [Release v2.0](https://github.com/bhavitanand/E-TAP-clean/releases/tag/v2.0)

A different bet: what if an ordinary person could check anything on their own computer, with no account and no cloud?

**What changed from v1**

- A local engine with deterministic, weighted rules, grouped so one signal is never counted twice.
- Five plain verdicts, from Dangerous to Inconclusive, each with up to three reasons and one next step. Missing checks were never treated as reassurance.
- Paste an SMS or WhatsApp text, check a link without visiting it, check a file name such as a disguised app package, or upload a file that is never run.
- English and Hindi explanations, read-aloud with on-device voices only, and an accessible, large-target interface.
- A technical mode for the evidence, SQLite history with export and deletion, and offline threat lists you import yourself.
- A Gmail extension designed around Google's official API and a paired local app, plus a portable Windows build.

**What it gave the later versions:** the habit of plain words, pasted-message checking, and saying "inconclusive" instead of guessing.

#### v3: First E-TAP

**17 Oct** · [Release v3.0](https://github.com/bhavitanand/E-TAP-clean/releases/tag/v3.0)

The platform gets its name. v3 takes the full v1 pipeline and makes it something that can be run and shared.

**What got better**

- Renamed to E-TAP and put online: dashboard, backend and a Gmail extension pointing at the hosted service.
- One command starts everything on a laptop, picks a free port, and can use an in-memory database so nothing needs installing.
- Safer defaults: the API accepts requests from the local app unless configured otherwise, instead of from any hosted site.
- Suspicious attachments now always get the full AI review: the quick triage model can no longer wave them through.
- Fixes for password-protected files and for email parts with missing headers.

#### v4: E-TAP Local, NSUT hackathon

**17 to 20 Oct** · [Release v4.0](https://github.com/bhavitanand/E-TAP-clean/releases/tag/v4.0)

The biggest leap. E-TAP stops only reading attachments and starts watching what they do, and the product is rebuilt around trust.

**The sandbox**

- Attachments opened in a disposable Windows 11 VirtualBox machine with no network, restored from a clean snapshot every time.
- Sysmon and Windows Defender events collected per file, including ZIP contents and the full process tree.
- A behaviour rule engine with 36 working rules mapped to MITRE ATT&CK. A run could raise the risk score, never lower it.

**Telling the truth**

- One verdict scale shared by every screen, and an evidence ledger that separates what was observed, what reputation services said and what the AI inferred.
- Link text compared with the real destination, QR codes traced, and a privacy policy deciding what may be sent to outside services.
- True-origin tracing that says when a mail provider hides the sender, and a location for every mail-server hop.
- Every provider reports whether it actually ran.
- An evaluation harness that measures false positives and misses.

**The product**

- A redesigned interface: an overview dashboard with real numbers, a live stage-by-stage timeline backed by background jobs, a report built around how risky, why and what to do, and trusted domains.
- Review workflow, recovery checklists, a redacted share pack, retention and analytics.
- The Gmail extension now fetches the original message.
- Tests grew from 30 to 172.

#### v5: GitLab hackathon

**17 to 25 Oct** · [Release v5.0](https://github.com/bhavitanand/E-TAP-clean/releases/tag/v5.0)

v4 needed the whole platform on one machine. v5 keeps E-TAP online and moves only the sandbox to the user's own PC.

**What got better**

- The **E-TAP Sandbox Agent**: a small program that runs next to your virtual machine, pairs with a short code and only ever makes outbound requests.
- A job queue that holds an attachment just until your agent has run it.
- Setup that checks the machine, verifies the virtual machine login actually works, and keeps secrets protected by Windows.
- Honest status: online, needs attention or offline, with the reason.
- **Standard analysis became the default**, with Deeper offered up front and what it needs written on the card, both on the website and in Gmail.
- A deliberate analysis animation with a cat mascot for each stage, and a fast option.
- An open, no-setup API in place of the sign-in layer, and automatic clean-up of expired reports.
- Tests grew to 208.

#### v6: E-TAP Clean, first snapshot

**30 Oct** · [Release v6.0](https://github.com/bhavitanand/E-TAP-clean/releases/tag/v6.0)

A clean repository that anyone can use and build on.

**What got better**

- The third-party rule collection was replaced by **53 original MIT-licensed rules**, each with its own tests, covering ten ATT&CK tactics.
- **VMware Workstation support** alongside VirtualBox.
- The agent download carries the address of the server it came from, so setup needs no configuration.
- An **MCP server**, so an AI agent can use E-TAP as a tool: analyse an email, fetch a report, list the detection rules.
- Ready-made hosting configuration for Render and Vercel.
- Tests grew to 276.

#### v7: Cloudinary and Notion

**25 to 31 Oct** · [Release v7.0](https://github.com/bhavitanand/E-TAP-clean/releases/tag/v7.0)

Showing the evidence, and getting the answer back to the person who asked.

**What got better**

- **Image evidence:** image attachments get a blurred preview you choose to reveal, with text read from them, removed when the report is deleted.
- **Share card:** a picture of the verdict to send back, carrying no message content and never saying "safe".
- **Paste a message:** an SMS or chat message with its links and files can be checked even though it was never an email.
- A large live view of the sandbox: waiting, running, and what it is doing right now.
- **63 behaviour rules**, 27 of them high severity, and wider VMware coverage.
- Tests grew to 299.

#### v8: WhatsApp bot, the current version

**30 Oct to now** · [Release v8.0](https://github.com/bhavitanand/E-TAP-clean/releases/tag/v8.0) (newer changes are on the main branch)

E-TAP goes to where the suspicious messages arrive, and gets its own identity.

**WhatsApp**

- Forward a message, link, image or document to the bot, through Meta's Cloud API or Twilio, with every incoming call signature-checked.
- Link your number to your account with a one-time code and read results under My reports. Numbers are stored only as keyed hashes.
- Files up to 25 MB, with large analyses taking turns so a small free server stays up.

**Accounts and privacy**

- Optional sign-in with an emailed code, no passwords. Checking never requires it.
- A privacy policy page.

**Sharper results**

- A more resilient Gemini chain, and an offline rule that catches pay-a-fee-before-a-deadline scams.
- Common mail providers no longer count as attacker infrastructure, official brand sending domains are recognised, and digit lookalikes such as zero for the letter o are caught.
- Re-analysis never lowers a sandbox score, and reports can be deleted one at a time without touching others.
- Plain wording for warnings and clearer text throughout.

**A new look**

- A welcome page set at sea, where a boat fishes the two cards out of the water.
- Day and night themes that follow your clock, with a sun, a moon and a switch.
- A cat logo, because cats catch fish and E-TAP catches phish.
- A sidebar that slides open on hover and shows your name, and a WhatsApp-style invitation on the dashboard.
- 470 backend, 40 website and 27 extension tests.

### Decisions and why

| Decision | Why |
|---|---|
| Plain words first, forensic detail second | Most people cannot read email headers. Analysts can still open everything. |
| "Not checked" is never "safe" | A silent failure that looks clean is how people get hurt. |
| Standard analysis is always the default | Nothing extra may get in a normal person's way. |
| Files open only in the user's own virtual machine | Nothing runs on the server and private mail is not sent to public sandboxes. |
| A sandbox run can only raise the score | Seeing nothing in a short run is not proof of safety. |
| Links are never followed | Opening a phishing link is what the attacker wants. |
| Sign-in is optional | Checking a message should never need an account. |

### Licence

The E-TAP code and its behaviour rules are open source under the [MIT licence](https://github.com/bhavitanand/E-TAP-clean/blob/main/LICENSE). Libraries keep their own licences.
