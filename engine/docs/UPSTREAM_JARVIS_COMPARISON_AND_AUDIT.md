# JARVIS Desktop AI comparison and MIDCRUSH-JARVIS audit

Audit date: 2026-12-26

Compared repository: https://github.com/asimayazmrd0987-glitch/JARVIS_Desktop_AI
Compared branch: `upgrade/screen-control-integration`

## Upstream feature inventory

The upstream README and source tree describe these capabilities:

- Electron desktop dashboard and local Python engine.
- Local Ollama chat; voice uses local Whisper/Piper components after optional setup.
- Webcam hand tracking with MediaPipe. Its documented gestures rotate/zoom the dashboard globe, swipe between dashboard panels or media tracks, and trigger voice listen/sleep.
- CPU/RAM telemetry, notes, reminders, weather, app launching, media controls and an activity view.
- Device selection, mic/speaker tests, camera controls, offline component checks and troubleshooting commands.
- Local camera processing; the README says frames are not saved.

## Feature comparison

| Capability | Upstream JARVIS Desktop AI | MIDCRUSH-JARVIS upgrade branch |
|---|---|---|
| Desktop interface / HUD | Electron dashboard and globe | PyQt desktop, orb/reactor HUD and overlays |
| Local model | Ollama | Ollama plus OpenAI-compatible local/remote provider support |
| Voice | Local Whisper/Piper setup and wake phrase | Existing JARVIS speech, wake-word, TTS and orb pipeline |
| System readings | CPU, RAM and battery telemetry | System monitoring and status panels |
| Notes and reminders | Local encrypted notes and reminder inbox | Existing memory, notes, reminders and routines |
| Weather | Open-Meteo with cache | Existing weather action/provider |
| App and media controls | Small allowlisted app/media set | Broader Windows desktop, window, keyboard, mouse and media controls |
| Browser | No comparable full browser agent described in README | Playwright/browser control plus foreground-tab selection |
| Screen understanding | Camera hand landmarks and dashboard globe | OS accessibility tree, screen reading, target matching, OCR/vision fallback and visible pointer feedback |
| Background work | Bounded chat and generation cancellation | Persistent task engine with checkpoints, quotas, retry/recovery, cancellation and reports |
| Connected apps | No comparable plugin directory described | Gmail/Google Workspace, GitHub, Jira, repository hosts, messaging and other plugin connectors |
| Repository providers | No repository hub described | GitHub, GitLab, Bitbucket, Azure DevOps, Forgejo/Gitea/Codeberg and Supabase inspection |

The two projects have different strengths. MIDCRUSH-JARVIS already covers most of the upstream's practical assistant features and goes further on PC interaction, browser automation, repository access and connected apps.

## Feature not currently matched

**Hand-gesture shortcuts:** the upstream has a MediaPipe hand recognizer. Its documented uses are primarily controlling its own globe/dashboard, switching panels/media, and triggering voice listen/sleep. This is not a general-purpose mouse/keyboard controller and should not be presented as one.

It is not copied in this batch. A new always-on camera/MediaPipe dependency would add CPU use and privacy surface to this Windows assistant, and the upstream repository tree does not expose an explicit top-level licence file. If implemented later, it should be an independently written, optional feature, off by default, with a visible camera indicator, an obvious stop control, and no gesture that confirms destructive or external actions.

## MIDCRUSH-JARVIS findings and fixes

### Fixed in this audit batch

0. **Gemini API-key storage was inconsistent.** The project had a DPAPI secret store, but the Gemini key was still written and read as plaintext by the settings manager, main session, Gemini client and several action modules. The settings manager now encrypts new keys, migrates legacy plaintext keys on first read when OS protection is available, decrypts only in memory, and protects keys supplied through config sync. All identified Gemini-key readers now use the central getter. Existing plaintext installations remain readable during migration.
1. **Background research fetch could inherit environment proxy settings.** The URL checker rejects loopback, private and link-local addresses, but Requests' default environment-proxy support could route a checked public URL through an ambient proxy. The fetcher now creates a dedicated session with `trust_env = False`; every redirect is still checked before it is followed. Added offline regression tests for proxy isolation and private/link-local address rejection.
2. **Jira JQL detection missed normal syntax.** The previous prefix check did not recognise forms such as `project = DEMO`, so a valid JQL query could be treated as ordinary text search. JQL field/operator detection now recognises common JQL prefixes, and an optional project filter is combined with a supplied JQL query before its ORDER BY clause. Added regression coverage.

### Remaining weakness to address next

1. **Workspace has two deliberately separate execution paths.** The foreground Workspace action is still handed to the active JARVIS session, so its status confirms acceptance rather than completion. This batch adds a separate persistent background-research path with task IDs, status lookup, cancellation requests, automatic checkpoint/recovery and report delivery. That background engine is deliberately restricted to research and task-folder files; it cannot control the desktop or operate connected-app plugins. Full multi-step PC/plugin orchestration with durable progress and approval state remains the major architecture gap.
2. **Gesture control remains a candidate feature, not an implemented capability.** It needs a separately designed, opt-in implementation and performance tests on modest Windows hardware.
3. **Remote write operations remain intentionally restricted.** Repository connectors are read-only. Messaging sends and other consequential operations must continue through existing approval flows.

## Safety and architecture decisions

- Do not copy upstream code without confirming its licence. Reimplement only useful ideas against MIDCRUSH-JARVIS's existing architecture.
- Keep hand tracking disabled until explicitly enabled and show when the camera is in use.
- Keep background agents away from arbitrary shell execution and unrestricted desktop control. Add any future actions through typed schemas, permission checks and explicit approvals.
- A tool call being issued is not proof that the requested application-level result occurred. Verify state after actions and report uncertainty honestly.

## Workspace integration added after the initial audit

The Workspace overlay now exposes **QUEUE RESEARCH**, **CHECK TASK** and **CANCEL TASK** controls. Queueing uses the existing persistent `researcher` agent with a bounded 15-minute default, panel delivery and `origin=workspace`. The status and cancellation helpers filter strictly to Workspace-originated tasks. Cancellation is reported as a request at the next safe round boundary; an already-dispatched request may finish. The foreground **SEND TASK TO JARVIS** path remains separate and continues to state that session acceptance is not task completion.

The Gemini-key change is covered by an offline regression test that verifies legacy migration, settings writes, cloud-sync writes and readback. The test uses a mocked protection boundary so it does not require a live account or disclose a real key.
