# VOLT Project Review

**Reviewed:** 27 July 2026  
**Status:** local Flask application; automated tests pass (`17 passed`).

## 1. Purpose and scope

VOLT is a local educational-robot platform with two connected web experiences:

1. A robot console for defining locations, starting navigation, monitoring the ESP32 connection, and managing local speech settings.
2. A department portal for students, doctors, and administrators to access announcements, course materials, profiles, schedules, and grades.

The application is intended to run on the same machine connected to the robot. It supports an ESP32 serial link and an automatic simulated transport when no serial port is configured. Arabic and English voice input/output are handled locally; an optional OpenAI-compatible Qwen endpoint supplies chat replies and proposes (but does not automatically execute) robot tools.

## 2. Technology stack and libraries

| Area | Technology | Role |
| --- | --- | --- |
| Web application | Flask | Routes, templates, JSON APIs, signed sessions and uploads |
| Persistence | SQLite (`sqlite3`) | Separate robot and portal databases |
| Robot link | `pyserial` | ESP32 serial/Bluetooth-style command transport |
| Speech-to-text | Faster-Whisper Small INT8, `sounddevice`, SciPy, NumPy | Local Arabic/English transcription on CPU |
| Text-to-speech | Piper, `pygame`, `pyttsx3`; macOS `say` | Offline speech, with layered fallbacks |
| AI integration | Python standard-library HTTP client | Optional OpenAI-compatible Qwen chat-completions endpoint |
| Matching | RapidFuzz | Local stored-question normalization/fuzzy matching utility |
| Portal import | pandas, openpyxl | CSV/XLS/XLSX user import |
| Configuration | `python-dotenv` | Loads `.env` at startup |
| Tests | pytest | Unit/integration-style tests using injected fakes and temporary SQLite databases |
| Hardware | ESP32 Arduino + `BluetoothSerial` | Receives robot commands and emits arrival acknowledgements |

Python packaging is defined in `pyproject.toml`: package name `volt-robot`, version `0.1.0`, Python `>=3.10`, and a `src/` layout. Runtime dependencies are currently kept in `requirements.txt` rather than duplicated in project metadata.

## 3. Repository structure

```text
Robot_Project/
├── app.py                         # Development launcher; starts Flask on PORT (default 8080)
├── README.md                      # Arabic setup overview
├── requirements.txt               # Runtime/test dependencies
├── pyproject.toml                 # Packaging and pytest configuration
├── PROJECT_REVIEW.md              # This review
├── src/volt/                      # Main Python package
│   ├── bootstrap.py               # Production composition root; creates all live components
│   ├── application.py             # Flask application factory and blueprint registration
│   ├── config.py                  # Environment-based Settings dataclass
│   ├── database.py                # Initializes both SQLite schemas and initial admin
│   ├── bluetooth_manager.py       # Serial transport plus no-hardware simulation
│   ├── ai/                        # Language detection, Qwen client, safe tool parsing
│   ├── robot/                     # Robot state machine and wire-protocol constants
│   ├── speech/                    # Recording, Faster-Whisper STT, Piper TTS, text cleanup
│   ├── services/                  # Local Arabic-aware command matching utility
│   ├── repositories/              # SQLite-only data access layer
│   ├── routes/                    # Flask blueprints: robot, chat, portal
│   ├── templates/                 # Server-rendered HTML views
│   ├── static/                    # CSS, browser JavaScript, uploaded materials and legacy HTML
│   └── prompts/                   # Arabic/English Qwen system prompts
├── tests/                         # 17 pytest cases across factories, routes, repositories and flows
├── hardware/esp32_code/           # Arduino sketch for the ESP32 command protocol
├── assets/models/                 # Local Piper voices and optional model cache
├── data/                          # `robot_config.db` and `portal.db` SQLite data
├── runtime/                       # Logs, captured/generated audio and presentation outputs
├── vendor/ffmpeg-8.1.1/           # Vendored FFmpeg source (~121 MB)
└── scripts/                       # Presentation-generation script
```

Generated Python caches (`__pycache__/`), audio captures, logs, SQLite data, uploaded files, model binaries, generated presentations, and vendored FFmpeg are present in the working tree. They are runtime/vendor assets rather than the primary application source.

## 4. Application architecture

```text
Browser
  ├─ Robot UI ─── robot blueprint ─── RobotRepository ── robot_config.db
  ├─ Chat UI ───── chat blueprint ─── RobotRepository ── conversation / AI logs
  └─ Portal UI ─── portal blueprint ── PortalRepository ─ portal.db
                                      │
                              Flask application factory
                                      │
                               bootstrap.py composition root
                  ┌───────────────────┼───────────────────┐
                  │                   │                   │
            RobotManager          Speech services      QwenClient (optional)
                  │                   │                   │
          BluetoothRobot       Vosk / Piper / OS     OpenAI-compatible API
                  │
           ESP32 serial link or simulation
```

`bootstrap.py` is the live runtime entry point. It configures a lazy CPU Faster-Whisper recognizer, the ESP32 transport, local Piper TTS, repositories, and optional Qwen. `application.py` remains lightweight so tests do not require audio models or hardware.

## 5. Main workflows

### Robot navigation

1. A browser selects a stored location or posts a validated tool request.
2. The robot route verifies the location and asks `RobotManager` to start a background task.
3. The manager sends command `1`, waits for ESP32 acknowledgement `2`, speaks the location description, sends return command `3`, then waits for acknowledgement `0`.
4. State changes (`outbound → arrived → speaking → returning → idle`, or `error`/`cancelled`) are recorded in `robot_logs` and exposed through the status API.
5. With no `ROBOT_PORT`, `BluetoothRobot` simulates acknowledgements after roughly two seconds, so this entire workflow can be demonstrated without hardware.

The ESP32 sketch currently delays ten seconds for outbound movement and two seconds for return, then emits the acknowledgement. Actual motor/navigation functions remain placeholders (`moveRobot()` and `goHome()`).

### Text and voice chat

1. The chat page submits text to `/api/chat`, or starts local microphone capture at `/trigger-local-record`.
2. Voice capture uses 16 kHz mono PCM and stops after detected silence; both Vosk models transcribe the temporary WAV.
3. Arabic characters choose the Arabic path; otherwise English is preferred.
4. Qwen is called only when `QWEN_BASE_URL` and `QWEN_MODEL` are configured. The system prompt includes locations, active announcements, and recent session history.
5. An AI response may contain strict JSON for an allowed tool. It is returned to the browser as `suggested_tool`; browser JavaScript asks the robot tool endpoint separately. The model cannot directly execute hardware operations.
6. Chat messages and AI-call metadata are stored per Flask session. The answer is spoken in a daemon thread using local TTS.

If Qwen is unavailable, current chat behavior returns a bilingual configuration-error message. Although stored command Q&A and fuzzy matching infrastructure exists, it is not used by the chat response path at present.

### Academic portal

1. Public pages show announcements, course materials grouped by academic year, and doctors.
2. Login supports `student`, `doctor`, and `admin` roles. Legacy plaintext passwords are accepted once and upgraded to Werkzeug hashes on a successful login.
3. Students view profile, attendance, and JSON-backed grades; doctors manage their own announcements; administrators manage users, all announcements/materials, and grades.
4. Administrators can upload approved material types (PDF and common image formats) or links, and import student/doctor data from CSV or Excel.

## 6. Data model

### `data/robot_config.db`

| Table | Contents |
| --- | --- |
| `windows_commands` | Editable question/answer pairs; default Arabic and English identity questions |
| `robot_settings` | Currently `voice_speed` (default `150`) |
| `locations` | Name, spoken description, and an unused `password` column |
| `robot_logs` | Task, requested location/user, state transition event, message, timestamp |
| `conversation_history` | Per-session user/assistant messages, language, timestamp |
| `ai_logs` | Qwen provider/model, optional proposed tool, duration, success, timestamp |

### `data/portal.db`

| Table | Contents |
| --- | --- |
| `users` | Code, password hash, identity, role, department/year, attendance, grades, doctor profile data |
| `announcements` | Content, creator identity, and optional expiry |
| `courses_materials` | Academic year, title, type (`link`/`file`), stored path or URL |

At initialization an `admin` account is created if missing, with `INITIAL_ADMIN_PASSWORD` or the fallback value `admin`.

## 7. HTTP interface

### Pages

| Route | View |
| --- | --- |
| `/` | Main landing page |
| `/page2` | Robot chat |
| `/navigation` | Robot location/navigation console |
| `/chat-admin` | Editable chat commands and voice speed |
| `/department-portal` | Public department portal |
| `/portal-courses`, `/portal-faculty` | Public materials/faculty pages |
| `/portal-login`, `/portal-dashboard` | Role-based portal login/dashboard |

### Robot JSON endpoints

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/go-to-location/<id>` | POST | Start a navigation task |
| `/api/execute-robot-tool` | POST | Execute `move_robot`, `return_robot`, or `stop_robot` |
| `/get-locations-list` | GET | List locations |
| `/add-location`, `/update-location`, `/delete-location/<id>` | POST/POST/DELETE | Location CRUD |
| `/set-voice-speed` | POST | Set clamped TTS rate (80–250) |
| `/api/robot/status` | GET | Canonical robot state and transport status |
| `/api/connection-status` | GET | Compatibility alias for status |
| `/api/robot-logs` | GET | Last 30 state/event records |
| `/api/reconnect-esp`, `/api/reset-busy` | POST | Reconnect transport / cancel current task |

### Chat JSON endpoints

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/api/chat` | POST | Text chat (maximum 600 characters) |
| `/trigger-local-record` | POST | Microphone capture, local transcription, and reply |
| `/api/ai-status` | GET | Whether Qwen is configured |
| `/api/chat-history` | GET/DELETE | Current session transcript / clear it |
| `/get-questions`, `/save-settings`, `/delete-question/<id>` | GET/POST/DELETE | Stored Q&A administration |
| `/trigger-snooze-voice` | POST | Play the English greeting |

The portal uses conventional form POST routes for announcements, course materials, grades, imports, users, and logout rather than JSON APIs.

## 8. Configuration and startup

The application loads `.env` from the project root. Important settings are:

| Variable | Default | Meaning |
| --- | --- | --- |
| `PORT` | `8080` | Flask server port |
| `SECRET_KEY` | random per launch | Flask session signing key |
| `ROBOT_PORT` | `COM4` on Windows; otherwise unset | Serial port; unset enables simulation |
| `ROBOT_DB_PATH`, `PORTAL_DB_PATH` | `data/*.db` | SQLite storage locations |
| `VOSK_EN_MODEL`, `VOSK_AR_MODEL` | `assets/models/vosk-model-*` | Speech-recognition model directories |
| `PIPER_AR_MODEL`, `PIPER_EN_MODEL` | `assets/models/models/*.onnx` | Local Piper voice models |
| `AR_TTS_ENGINE`, `AR_SYSTEM_VOICE` | `system`, `Majed` | macOS Arabic voice preference |
| `VOICE_MAX_RECORD_SECONDS`, `VOICE_SILENCE_SECONDS` | `8`, `0.7` | Voice-capture limits |
| `ROBOT_OUTBOUND_TIMEOUT`, `ROBOT_RETURN_TIMEOUT` | `60`, `60` | Acknowledgement timeouts |
| `QWEN_BASE_URL`, `QWEN_API_KEY`, `QWEN_MODEL`, `QWEN_TIMEOUT` | empty / `20` | Optional AI endpoint configuration |
| `INITIAL_ADMIN_PASSWORD` | `admin` | Initial portal admin password |

Run locally:

```bash
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://localhost:8080`. For development imports, use `pip install -e .`. Microphone capture needs system PortAudio (for example, `brew install portaudio` on macOS).

## 9. Verification and code quality

The test suite is configured through `pyproject.toml` with `src` on `pythonpath`. It covers:

- application-factory dependency injection;
- SQLite schema bootstrap;
- robot repository CRUD, audit logs, state machine, APIs, and tool rejection;
- portal repository, public routes, and login;
- language normalization and fuzzy matching;
- valid/invalid AI tool parsing; and
- chat routes/history/status behavior.

Latest review execution:

```text
.venv/bin/python -m pytest -q
17 passed in 11.88s
```

Positive design choices include repository isolation, a testable Flask factory, a single-task robot lock, background task/TTS execution, tool-name/argument validation, bounded voice recording, Flask upload size limits, secure random upload filenames, and non-fatal audit logging.

## 10. Findings and recommended next steps

### High priority before any network exposure

1. **Protect robot-control and management endpoints.** Robot location CRUD, task start/cancel, voice settings, chat-command administration, and greeting endpoints have no authentication/authorization checks. The application binds to `0.0.0.0`; anyone able to reach the server can issue requests. Keep it local or restrict the host/firewall immediately, then require an authenticated administrative role for control endpoints.
2. **Set `SECRET_KEY` and `INITIAL_ADMIN_PASSWORD`.** The default admin password is `admin`; an omitted secret key changes every restart. Require non-default values in any real deployment (the existing `Settings.require_production_secret()` helper is not invoked).
3. **Add CSRF protection.** Session-authenticated portal POST forms currently lack CSRF tokens. Add Flask-WTF or an equivalent CSRF mechanism before serving users outside a trusted local setup.

### Maintainability and operational improvements

4. **Make the intended chat mode explicit.** `conversation_service.match_command` and editable `windows_commands` are implemented and tested but currently unused in `answer_text`, whose docstring says Qwen is primary. Either use local matching before/when Qwen is unavailable, or remove/rename the dormant administration UI to avoid misleading operators.
5. **Replace ESP32 delay placeholders with non-blocking motor/navigation code.** The sketch’s `delay(10000)` prevents it from processing commands while moving and does not control hardware yet. Emit acknowledgements from actual completion conditions and document the physical safety/stop behavior.
6. **Reconcile documentation paths.** `README.md` names Piper models under `assets/models/*.onnx`, but configuration and committed models use `assets/models/models/*.onnx`. It also links to `docs/RUNBOOK_AR.md` and `docs/IMPLEMENTATION_STATUS_AR.md`, which are not present in this checkout.
7. **Separate generated/runtime data from source control.** The repository currently contains very large local models (~6.6 GB assets), captured audio, databases, logs, uploads, generated presentations, caches, and FFmpeg source. Add an explicit `.gitignore` and a setup/download script or release artifact strategy; retain only small required metadata where possible.
8. **Harden input and error handling.** Validate `role_type` on import, limit/validate external material URLs, use more targeted exceptions around Excel processing, and return clearer error responses for malformed location IDs. Consider database connection timeout/WAL settings if concurrent local use grows.
9. **Add deployment controls.** Flask’s development server is suitable for local demonstration, not production. Add a production server configuration, health check, backup/recovery procedure for both SQLite files, log rotation ownership, and documented hardware reconnect procedures.

## 11. File-by-file ownership summary

| Area | Key files | Responsibility |
| --- | --- | --- |
| Startup | `app.py`, `src/volt/bootstrap.py`, `config.py`, `application.py` | Launcher, configuration, live dependency wiring, Flask factory |
| Persistence | `database.py`, `repositories/robot_repository.py`, `repositories/portal_repository.py` | Schema initialization, migrations and all SQLite access |
| Robot | `bluetooth_manager.py`, `robot/manager.py`, `robot/commands.py`, `routes/robot.py` | Link, simulation, task state machine, protocol and HTTP control |
| Speech/AI | `speech/*.py`, `ai/*.py`, `services/conversation_service.py`, `routes/chat.py`, `prompts/*.md` | Recording, STT/TTS, language selection, Qwen integration, chat APIs |
| Portal | `routes/portal.py`, `templates/portal_*.html`, `templates/department_portal.html` | Login, role gating, announcement/material/grade/user workflows |
| Web client | `templates/main.html`, `robot_chat.html`, `robot_navigation.html`, `chat_admin.html`, `static/css/*`, `static/js/robot_chat.js` | Page layout and browser requests |
| Hardware | `hardware/esp32_code/esp32_code.ino` | Command acknowledgement demonstration firmware |
| Quality | `tests/*.py` | Regression checks across core boundaries |

## 12. Conclusion

VOLT has a sensible local-first structure and is readily demonstrable in simulation: its clear separation of routes, repositories, orchestration, and hardware/audio services is its strongest foundation. The next engineering focus should be access control and deployment safety, followed by closing the local-command/Qwen workflow gap and turning the ESP32 demonstration sketch into robust physical navigation firmware.
