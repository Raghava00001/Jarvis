# JARVIS — Just A Rather Very Intelligent System
## AI Voice Assistant Project Documentation

**Creator:** Raghava  
**Date:** January 2026 – November 2026 (v2.10)  
**Platform:** Windows 10/11 (Python 3.12)

---

## 1. Problem Statement

Current personal computing requires constant manual interaction — typing, clicking, and navigating between applications. Users must repeatedly switch contexts, breaking concentration and productivity. Existing voice assistants (Siri, Cortana, Google Assistant) are cloud-dependent, lack deep system-level control, and provide generic, personality-less responses.

**JARVIS solves this** by providing a unified, intelligent interface that allows a user to control their entire computer through **natural voice commands, hand gestures, and facial recognition**, while maintaining personalized, context-aware conversation with an Iron Man JARVIS-inspired personality — all running **locally** on the user's machine.

---

## 2. Justification

| Need | How JARVIS Addresses It |
|------|------------------------|
| **Hands-free Computing** | Voice and gesture control for users who are multitasking, cooking, exercising, or working away from keyboard |
| **Accessibility** | People with motor impairments can control their computer entirely through voice and hand gestures |
| **Efficiency** | Compound commands like *"set alarm in 5 minutes and open YouTube"* eliminate repetitive manual steps |
| **Personalization** | Face-authenticated, mood-aware AI that remembers past interactions and adapts behavior |
| **Privacy** | Runs locally on the user's machine — unlike cloud-only assistants, no data leaves the device |
| **System Integration** | Deep Windows integration — volume, brightness, Bluetooth, app launching, screenshot, shutdown — all via voice |
| **Entertainment** | Jokes, stories, news with AI-generated opinions, music control via gestures |

---

## 3. Tools & Technologies

### 3.1 Programming Language
- **Python 3.12** — Core backend, AI logic, system control
- **HTML5/CSS3/JavaScript** — Browser-based HUD (Heads-Up Display)

### 3.2 AI & Machine Learning

| Component | Technology | Purpose |
|-----------|-----------|---------|
| LLM (Voice) | Gemini Live API, `gemini-2.5-flash-native-audio` | Full-duplex real-time voice conversation with tool calls |
| LLM (Text) | Google Gemini Flash (`gemini-flash-latest`), local Ollama model offline | Open-ended typed questions when Live mode is off |
| Knowledge Q&A | Groq, Llama 3.3 70B (OpenRouter fallback) | Answers, stories, poems, definitions |
| Intent Classification | SentenceTransformer (MiniLM) | Classify user commands into intents (open app, set alarm, etc.) |
| Emotion Detection | DeepFace or FER (optional install) + text cues | Detect user mood from the face; text-based mood works without them |
| Face Recognition | FaceNet-PyTorch, DeepFace | Owner authentication and access control |
| Hand Gesture Detection | MediaPipe HandLandmarker | Touchless control via 21-point hand tracking |

### 3.3 Voice & Audio

| Component | Technology |
|-----------|-----------|
| Speech Recognition | Gemini Live (primary), Google Speech API (fallback) |
| Text-to-Speech | Edge TTS (primary), Browser Web Speech API (HUD fallback) |
| Audio Control | `pycaw` (Windows Core Audio API) |

### 3.4 System Integration

| Component | Technology |
|-----------|-----------|
| App Launching | `subprocess`, `os.startfile()` |
| Brightness Control | `screen_brightness_control` |
| Keyboard/Mouse Simulation | `pyautogui` |
| Bluetooth Toggle | PowerShell `Windows.Devices.Radios` API |
| Screenshot | `pyautogui.screenshot()` |
| System Shutdown | `shutdown /s /t 5` via subprocess |

### 3.5 Communication & GUI

| Component | Technology |
|-----------|-----------|
| Real-time Server↔HUD | WebSocket (`websockets` library) |
| HUD Rendering | HTML5 Canvas, CSS3 animations, JavaScript |
| News/Weather Data | `requests`, `BeautifulSoup`, OpenWeatherMap API |

---

## 4. System Architecture

```
┌──────────────────────────────────────────────────────────┐
│                    JARVIS SYSTEM                         │
│                                                          │
│  ┌──────────┐  ┌──────────────┐  ┌───────────────────┐  │
│  │  Voice    │  │  Camera      │  │  Text Input       │  │
│  │  (Mic)    │  │  (Webcam)    │  │  (HUD Chat Box)   │  │
│  └────┬─────┘  └──────┬───────┘  └────────┬──────────┘  │
│       │               │                   │              │
│       ▼               ▼                   │              │
│  ┌─────────┐  ┌──────────────┐            │              │
│  │ Speech   │  │ Gesture +    │            │              │
│  │ Recog.   │  │ Face + Mood  │            │              │
│  └────┬─────┘  └──────┬───────┘            │              │
│       │               │                   │              │
│       └───────┬───────┴───────────────────┘              │
│               ▼                                          │
│  ┌─────────────────────────────────────┐                 │
│  │    WebSocket Server (Port 8765)     │                 │
│  │    ┌───────────────────────┐        │                 │
│  │    │  Command Pipeline     │        │                 │
│  │    │  1. Wake Word Strip   │        │                 │
│  │    │  2. Spell Correction  │        │                 │
│  │    │  3. Stop/Quiet Check  │        │                 │
│  │    │  4. Pre-Router Match  │        │                 │
│  │    │  5. ML Intent Router  │        │                 │
│  │    │  6. Legacy Handler    │        │                 │
│  │    │  7. AI Knowledge      │        │                 │
│  │    └───────────────────────┘        │                 │
│  └───────────────┬─────────────────────┘                 │
│                  │                                       │
│    ┌─────────────┼─────────────────┐                     │
│    ▼             ▼                 ▼                     │
│  ┌─────┐  ┌──────────┐  ┌──────────────┐                │
│  │ TTS │  │ System   │  │ AI Response  │                │
│  │ Out │  │ Actions  │  │ (Groq/Gemini)│                │
│  └─────┘  └──────────┘  └──────────────┘                │
│                                                          │
│  ┌──────────────────────────────────────┐                │
│  │    Browser HUD (Port 8080)          │                │
│  │    Globe + Chat + Stats + Controls  │                │
│  └──────────────────────────────────────┘                │
└──────────────────────────────────────────────────────────┘
```

---

## 5. Algorithms

### 5.1 Intent Classification Pipeline

```
User Input
    │
    ▼
Wake Word Stripping ("jarvis open youtube" → "open youtube")
    │
    ▼
Spell Correction (SentenceTransformer similarity matching)
    │
    ▼
Pre-Router (exact keyword match for critical commands)
    ├── "shut up" / "keep quiet" → Stop Speaking + Quiet Mode
    ├── "shutdown" → Exit JARVIS Process
    ├── "turn off bluetooth" → PowerShell Radio Toggle
    ├── "switch off laptop" → System Shutdown
    │
    ▼
ML Intent Classifier (SentenceTransformer embeddings)
    ├── Encode user input → 384-dim vector
    ├── Compare against pre-defined intent embeddings via cosine similarity
    ├── Route to handler if confidence > threshold
    │
    ▼
Legacy Pattern Handler (fallback keyword matching)
    ├── "what time" → datetime.now()
    ├── "open <app>" → subprocess launch
    ├── "volume up/down" → pycaw adjustment
    │
    ▼
AI Knowledge Layer (Groq Llama 3.3 70B; Gemini Flash for typed questions; Ollama offline)
    └── General conversation with Iron Man JARVIS personality
```

### 5.2 Gesture Detection Algorithm (MediaPipe)

```
Camera Frame (640×480 BGR)
    │
    ▼
Convert BGR → RGB → MediaPipe Image
    │
    ▼
HandLandmarker.detect() → 21 hand landmarks (x, y, z)
    │
    ▼
Calculate Features:
    ├── Palm Center = avg(wrist, middle_MCP)
    ├── Velocity = Δpalm / Δframe (smoothed)
    ├── Pinch Distance = dist(thumb_tip, index_tip)
    ├── Hand Angle = arctan2(middle_MCP - wrist)
    │
    ▼
Priority-Ordered Gesture Classification:
    1. Open Palm (≥4 fingers extended)  → stop_speaking
    2. Pinch (thumb-index < 0.05)       → play_pause / select
    3. Zoom (thumb-index > 0.12)        → zoom_in
    4. Rotation (Δangle > 0.02)         → seek / rotate globe
    5. Horizontal Swipe (vel_x > 0.015) → next / previous
    6. Vertical Swipe (vel_y > 0.015)   → scroll / volume
```

### 5.3 TTS Echo Prevention (2-Layer)

```
Layer 1: Flag-Based
    Before JARVIS speaks → mic_muted = True
    After speech ends → mic_muted = False (timed delay)

Layer 2: Content-Based
    For each voice input:
        Compare word set against last 3 JARVIS responses
        If word overlap > 50% → DROP as echo

Quiet Mode:
    After "shut up" → quiet_mode = True
    Voice loop only listens for wake word ("Jarvis" / "Friday")
    All other input is silently ignored
```

### 5.4 Face Recognition Algorithm

```
Registration:
    Capture 5 webcam frames → Detect face with MTCNN
    → Extract 512-dim embedding with InceptionResnetV1
    → Store embeddings + UserProfile in a JSON file (face_encodings.json; old pickle files are migrated)

Verification:
    Capture frame → Enhance low-light (CLAHE on LAB)
    → Detect face → Extract embedding
    → Compare against stored embeddings (cosine similarity)
    → If similarity > 0.7 → OWNER verified
    → If similarity > 0.5 → KNOWN_GUEST
    → Else → UNKNOWN
```

---

## 6. Approach & Implementation

### Phase 1: Core Foundation
- Built WebSocket server as the communication backbone
- Implemented voice recognition with Google Speech API  
- Created basic intent classification with keyword matching

### Phase 2: AI Integration
- Integrated Google Gemini Flash for intelligent conversation (the 2.0 model was later retired; `gemini-flash-latest` now)
- Added Gemini Live API (`gemini-2.5-flash-native-audio`) for full-duplex real-time voice
- Engineered Iron Man JARVIS personality prompt (dry wit, probability framing, loyal obedience)

### Phase 3: System Control
- Implemented Windows system commands: volume, brightness, app launching
- Added Bluetooth toggle via PowerShell Windows.Devices.Radios API
- Built compound command splitting ("do X and Y and Z")
- Added laptop shutdown/restart with safety delay

### Phase 4: Computer Vision
- Integrated MediaPipe HandLandmarker for gesture control
- Implemented face recognition with FaceNet-PyTorch
- Added emotion detection with CNN model
- Built app-aware gesture mapping (YouTube, Spotify, browser, PDF, globe)

### Phase 5: HUD Development
- Created browser-based HUD with WebSocket real-time updates
- Built 3D globe visualization with news integration
- Added chat interface, system stats, and mood indicators
- Implemented Web Speech API for browser-based TTS

### Phase 6: Bug Fixing & Polish
- Fixed TTS echo (2-layer prevention: flag + content matching)
- Added quiet mode for "shut up"/"keep quiet" commands
- Implemented silent mode for stop/shutdown responses
- Tuned gesture priority (open_palm before pinch/zoom)
- Removed robotic personality quirks (scripted phrases, excessive "sir")

---

### Phase 7: Hardening (v2.1 – v2.9, November 2026)
- **Security:** WebSocket origin check + per-session token (any website could previously send commands), no shell injection, XSS-safe HUD, PC shutdown/restart always confirmed, personal data removed from the repo and its history
- **Architecture:** one module identity (37 modules were loaded twice) and a service registry so every subsystem exists once (alarms, reminders and hotkeys were duplicated)
- **Correctness:** wake word for Gemini Live, real news instead of placeholder headlines, per-city weather, 15+ routing and crash fixes found by running real commands through the pipeline, and a fix for a native audio crash
- **Speed:** startup 15.5 s → 4.8 s
- **Stability (v2.8):** one voice per reply, no WebSocket task leaks or event-loop blocking, Gemini Live reconnects
- **Features (v2.9):** hand gestures, WhatsApp drafts sent only on a spoken "send", mood-aware replies; fixes from real use (honest volume/brightness, conversation follow-ups, English replies, stories told aloud)
- **Quality (v2.10):** logging instead of print, no silent excepts, the server split into parts, every feature audited end to end
- **Tests:** 90 → 665, including architecture invariants and a real-pipeline command corpus

---

## 7. Features Summary

Status as verified in November 2026 (v2.10: ~110 commands and all 36 voice tools run through the real server) by running real commands through the
pipeline and live sessions. ⚠️ = works, with a dependency or a part not verified live.

| Feature | Status |
|---------|--------|
| Gemini Live voice (two-way) | ✅ Working |
| Wake word ("Jarvis"/"Friday", then a 5-minute follow-up window, JARVIS_AWAKE_WINDOW) | ✅ Working, verified against the Live API; ⚠️ not yet tested with a real microphone |
| Typed commands in the HUD | ✅ Working |
| AI conversation, translation, definitions (Groq/Gemini) | ✅ Working |
| Iron Man JARVIS personality, JARVIS ↔ FRIDAY | ✅ Working |
| Open/close apps | ✅ Working |
| Volume, brightness, Bluetooth | ✅ Working |
| Screenshot, screen lock | ✅ Working |
| Screen control (scroll, tabs, zoom, windows) | ✅ Working |
| Laptop shutdown/restart (with confirmation) | ✅ Working |
| Alarm, timer, reminders, tasks | ✅ Working |
| Notes ("take a note…", "show my notes") | ✅ Working |
| Calculator ("25 times 4", "15 percent of 200") | ✅ Working |
| Memory ("remember that…", "what is my…") | ✅ Working |
| Typo correction for command words | ✅ Working |
| Clipboard reading | ✅ Working |
| News (real headlines by category, topic briefings) | ✅ Working |
| Weather (any city) | ✅ Working |
| Music / YouTube playback | ✅ Working |
| Compound commands, spell correction | ✅ Working |
| TTS (Edge TTS, offline fallback, no overlapping speech) | ✅ Working |
| Browser HUD, Feature Hub | ✅ Working |
| WhatsApp message sending | ⚠️ Draft typed in WhatsApp Desktop, sent on a spoken "send"; verified with the app automated, not yet with a real send |
| Face recognition | ⚠️ Runs; owner matching depends on registration and lighting |
| Hand gestures | ⚠️ Working end to end with recorded hand positions; sensitivity not yet tuned on a real camera |
| Emotion detection, mood-aware replies | ⚠️ Text mood shapes replies; face emotion needs DeepFace or FER (`requirements-optional.txt`) |
| Screen reading, "what is this?" | ✅ Working (Gemini vision; Tesseract used if installed) |
| Email (Gmail) | 🔧 Needs Gmail credentials |
| Google Calendar | 🔧 Needs Google API credentials |

---

## 8. Future Enhancements

1. **NVIDIA Voice Model** — Replace browser TTS with NVIDIA open-source voice model for more natural, low-latency voice-to-voice conversation
2. **Smart Home Integration** — IoT control for lights, temperature, appliances
3. **User Presence Detection** — Activate/deactivate based on whether the user is at the desk
4. **Multi-User Support** — Different permissions and preferences per face-recognized user
5. **Plugin System** — Allow third-party skill development

---

*Last updated: November 2026 (v2.10); model, face-data and wake-window lines refreshed for v2.13. Current setup and architecture: README.md and docs/ARCHITECTURE.md.*
