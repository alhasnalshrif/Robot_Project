import fs from "node:fs/promises";
import path from "node:path";
import { Presentation, PresentationFile } from "/Users/user/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/.pnpm/@oai+artifact-tool@file+local-deps+-oai-artifact-tool-oai-artifact_tool-2.8.11.tgz/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs";

const ROOT = "/Volumes/Untitled/Robot_Project - Copy (2)";
const WORKSPACE = "/private/tmp/codex-presentations/manual-python-robot-presentation";
const TMP_DIR = path.join(WORKSPACE, "tmp");
const PREVIEW_DIR = path.join(TMP_DIR, "preview");
const LAYOUT_DIR = path.join(TMP_DIR, "layout");
const QA_DIR = path.join(TMP_DIR, "qa");
const OUTPUT_DIR = path.join(ROOT, "outputs");
const FINAL_PPTX = path.join(OUTPUT_DIR, "python-flask-robotics-presentation-english.pptx");
const TOTAL_SLIDES = 10;

const colors = {
  ink: "#0F2028",
  navy: "#071B24",
  deep: "#041018",
  teal: "#00A896",
  mint: "#BFF7EA",
  amber: "#F5B841",
  coral: "#FF6B5A",
  paper: "#EEF6F3",
  line: "#B8D0CB",
  muted: "#536D69",
  codeBg: "#0D1A22",
  white: "#FFFFFF",
  blue: "#D6E8FF",
  greenSoft: "#E0F7EF",
  amberSoft: "#FFF0C7",
};

async function writeBlob(filePath, blob) {
  await fs.writeFile(filePath, new Uint8Array(await blob.arrayBuffer()));
}

function addText(slide, text, pos, opts = {}) {
  const shape = slide.shapes.add({
    geometry: "textbox",
    position: pos,
    fill: "none",
    line: { style: "solid", fill: "none", width: 0 },
  });
  shape.text = text;
  shape.text.style = {
    typeface: opts.typeface || "Aptos",
    fontSize: opts.fontSize || 22,
    bold: Boolean(opts.bold),
    color: opts.color || colors.ink,
    alignment: opts.alignment || "left",
  };
  return shape;
}

function addBox(slide, pos, fill = colors.white, line = colors.line) {
  return slide.shapes.add({
    geometry: "roundRect",
    position: pos,
    fill,
    line: { style: "solid", fill: line, width: 1 },
    borderRadius: "rounded-lg",
    shadow: "shadow-sm",
  });
}

function addFooter(slide, index) {
  addText(slide, `VOLT Educational Robot | ${index}/${TOTAL_SLIDES}`, {
    left: 72,
    top: 670,
    width: 1136,
    height: 24,
  }, { fontSize: 11, color: colors.muted });
}

function addTitle(slide, title, eyebrow, index) {
  slide.shapes.add({
    geometry: "rect",
    position: { left: 0, top: 0, width: 1280, height: 160 },
    fill: colors.navy,
    line: { style: "solid", fill: colors.navy, width: 0 },
  });
  slide.shapes.add({
    geometry: "rect",
    position: { left: 0, top: 150, width: 1280, height: 10 },
    fill: colors.teal,
    line: { style: "solid", fill: colors.teal, width: 0 },
  });
  addText(slide, eyebrow, { left: 72, top: 36, width: 520, height: 26 }, {
    fontSize: 13,
    bold: true,
    color: colors.mint,
  });
  addText(slide, title, { left: 72, top: 70, width: 1050, height: 60 }, {
    fontSize: 36,
    bold: true,
    color: colors.white,
  });
  addFooter(slide, index);
}

function addBullet(slide, text, x, y, width, opts = {}) {
  slide.shapes.add({
    geometry: "ellipse",
    position: { left: x, top: y + 10, width: 9, height: 9 },
    fill: opts.dot || colors.amber,
    line: { style: "solid", fill: opts.dot || colors.amber, width: 0 },
  });
  addText(slide, text, { left: x + 26, top: y, width: width - 26, height: opts.height || 44 }, {
    fontSize: opts.fontSize || 19,
    color: opts.color || colors.ink,
    bold: opts.bold || false,
  });
}

function addCode(slide, code, pos, title = "code", fontSize = 12) {
  addBox(slide, pos, colors.codeBg, colors.codeBg);
  slide.shapes.add({
    geometry: "rect",
    position: { left: pos.left, top: pos.top, width: pos.width, height: 42 },
    fill: colors.deep,
    line: { style: "solid", fill: colors.deep, width: 0 },
  });
  addText(slide, title, { left: pos.left + 22, top: pos.top + 18, width: pos.width - 44, height: 22 }, {
    fontSize: 13,
    bold: true,
    color: colors.mint,
  });
  addText(slide, code, { left: pos.left + 22, top: pos.top + 52, width: pos.width - 44, height: pos.height - 66 }, {
    typeface: "Menlo",
    fontSize,
    color: "#EAF7F4",
  });
}

function addInfoCard(slide, title, body, pos, accent = colors.teal) {
  addBox(slide, pos, colors.white, colors.line);
  slide.shapes.add({
    geometry: "rect",
    position: { left: pos.left, top: pos.top, width: 10, height: pos.height },
    fill: accent,
    line: { style: "solid", fill: accent, width: 0 },
  });
  addText(slide, title, { left: pos.left + 28, top: pos.top + 18, width: pos.width - 56, height: 30 }, {
    fontSize: 22,
    bold: true,
    color: accent,
  });
  addText(slide, body, { left: pos.left + 28, top: pos.top + 58, width: pos.width - 56, height: pos.height - 72 }, {
    fontSize: 18,
    color: colors.ink,
  });
}

function addTag(slide, text, x, y, w, fill = colors.mint) {
  addBox(slide, { left: x, top: y, width: w, height: 42 }, fill, fill);
  addText(slide, text, { left: x + 12, top: y + 9, width: w - 24, height: 24 }, {
    fontSize: 17,
    bold: true,
    color: colors.ink,
    alignment: "center",
  });
}

async function main() {
  await fs.mkdir(PREVIEW_DIR, { recursive: true });
  await fs.mkdir(LAYOUT_DIR, { recursive: true });
  await fs.mkdir(QA_DIR, { recursive: true });
  await fs.mkdir(OUTPUT_DIR, { recursive: true });

  await fs.writeFile(path.join(TMP_DIR, "source-notes.txt"), [
    "Sources used for the English presentation:",
    "- User requested an English enhanced version of the Python, Flask, and libraries deck.",
    "- Local project files: app.py, requirements.txt, bluetooth_manager.py, database.py, esp32_code/esp32_code.ino.",
    "- Code examples are shortened from the local codebase for slide readability.",
  ].join("\n"));

  await fs.writeFile(path.join(TMP_DIR, "slide-plan.txt"), [
    "Mode: create",
    "Slide count: 10",
    "Audience: academic project discussion.",
    "Style: polished English technical deck with stronger narrative and readable code.",
    "Slides: overview, technology choice, backend architecture, library map, Flask routing, startup logic, SQLite, speech recognition, command response, ESP32 handshake.",
  ].join("\n"));

  const presentation = Presentation.create({ slideSize: { width: 1280, height: 720 } });

  // Slide 1
  {
    const slide = presentation.slides.add();
    slide.background.fill = colors.paper;
    slide.shapes.add({ geometry: "rect", position: { left: 0, top: 0, width: 420, height: 720 }, fill: colors.navy, line: { style: "solid", fill: colors.navy, width: 0 } });
    slide.shapes.add({ geometry: "ellipse", position: { left: 76, top: 116, width: 270, height: 270 }, fill: colors.navy, line: { style: "solid", fill: colors.mint, width: 12 } });
    addText(slide, "VOLT", { left: 106, top: 202, width: 210, height: 70 }, { fontSize: 52, bold: true, color: colors.white, alignment: "center" });
    addText(slide, "Educational Robot", { left: 94, top: 284, width: 236, height: 34 }, { fontSize: 18, color: colors.mint, alignment: "center" });
    addBox(slide, { left: 472, top: 92, width: 720, height: 246 }, colors.white, "#D7E6E2");
    addText(slide, "Python Backend & Libraries", { left: 510, top: 122, width: 640, height: 54 }, { fontSize: 40, bold: true, alignment: "center" });
    addText(slide, "This section explains how Python, Flask, and the supporting libraries form the software backbone of the VOLT Educational Robot.", {
      left: 520,
      top: 204,
      width: 620,
      height: 66,
    }, { fontSize: 22, color: colors.muted, alignment: "center" });
    addText(slide, "The backend connects the web interface, voice processing, local data storage, and ESP32 communication into one controlled workflow.", {
      left: 520,
      top: 282,
      width: 620,
      height: 48,
    }, { fontSize: 18, color: colors.muted, alignment: "center" });
    addTag(slide, "Web Control", 1010, 410, 150, colors.mint);
    addTag(slide, "Voice AI", 830, 410, 150, colors.amberSoft);
    addTag(slide, "Data Layer", 650, 410, 150, colors.blue);
    addTag(slide, "Hardware Link", 470, 410, 150, colors.greenSoft);
    addInfoCard(slide, "Presentation Focus", "Why Python was selected, how Flask exposes the interface, and how libraries such as Vosk, SQLite, gTTS, pyttsx3, threading, and pyserial work together inside the robot system.", {
      left: 472,
      top: 512,
      width: 720,
      height: 116,
    }, colors.teal);
    addFooter(slide, 1);
  }

  // Slide 2
  {
    const slide = presentation.slides.add();
    slide.background.fill = colors.paper;
    addTitle(slide, "Why Python and Flask?", "Technology Choice", 2);
    addBox(slide, { left: 72, top: 190, width: 350, height: 390 });
    addBox(slide, { left: 465, top: 190, width: 350, height: 390 });
    addBox(slide, { left: 858, top: 190, width: 350, height: 390 });
    addText(slide, "Python", { left: 112, top: 226, width: 270, height: 40 }, { fontSize: 30, bold: true, color: colors.teal, alignment: "center" });
    addBullet(slide, "Widely used in AI, robotics, automation, and rapid prototyping.", 118, 306, 250, { height: 70 });
    addBullet(slide, "Readable syntax makes the backend easier to explain and maintain.", 118, 396, 250, { height: 70 });
    addBullet(slide, "Rich ecosystem for audio, databases, web APIs, and hardware control.", 118, 486, 250, { height: 70 });
    addText(slide, "Flask", { left: 505, top: 226, width: 270, height: 40 }, { fontSize: 30, bold: true, color: colors.teal, alignment: "center" });
    addBullet(slide, "Lightweight framework for pages, forms, and API endpoints.", 510, 306, 250, { height: 70 });
    addBullet(slide, "Integrates directly with Python functions and libraries.", 510, 396, 250, { height: 70 });
    addBullet(slide, "Returns JSON responses that the web interface can react to.", 510, 486, 250, { height: 70 });
    addText(slide, "Project Impact", { left: 898, top: 226, width: 270, height: 40 }, { fontSize: 30, bold: true, color: colors.teal, alignment: "center" });
    addBullet(slide, "One backend layer manages voice, data, navigation, and hardware signals.", 904, 306, 250, { height: 80 });
    addBullet(slide, "Simulation mode supports testing without the physical robot.", 904, 406, 250, { height: 70 });
    addBullet(slide, "The system can be expanded by adding new routes or commands.", 904, 496, 250, { height: 70 });
  }

  // Slide 3
  {
    const slide = presentation.slides.add();
    slide.background.fill = colors.paper;
    addTitle(slide, "Backend System Flow", "Architecture", 3);
    const nodes = [
      ["User Interface", 92, "HTML / buttons / forms"],
      ["Flask Routes", 302, "requests + JSON"],
      ["Python Logic", 512, "voice + DB + state"],
      ["SQLite", 722, "commands + locations"],
      ["ESP32 Robot", 932, "serial / Bluetooth"],
    ];
    for (const [title, x, sub] of nodes) {
      addBox(slide, { left: x, top: 210, width: 170, height: 116 });
      addText(slide, title, { left: x + 12, top: 238, width: 146, height: 28 }, { fontSize: 19, bold: true, alignment: "center" });
      addText(slide, sub, { left: x + 12, top: 280, width: 146, height: 24 }, { fontSize: 13, color: colors.muted, alignment: "center" });
    }
    for (const x of [262, 472, 682, 892]) {
      slide.shapes.add({ geometry: "rightArrow", position: { left: x, top: 246, width: 42, height: 38 }, fill: colors.amber, line: { style: "solid", fill: colors.amber, width: 0 } });
    }
    addInfoCard(slide, "How the backend coordinates the robot", "A request starts from the interface, moves through Flask, is handled by Python logic, reads or updates SQLite when needed, and finally sends a simple command to ESP32 for physical execution.", {
      left: 140,
      top: 408,
      width: 1000,
      height: 132,
    }, colors.teal);
  }

  // Slide 4
  {
    const slide = presentation.slides.add();
    slide.background.fill = colors.paper;
    addTitle(slide, "Library Map: What Each Package Does", "Libraries", 4);
    const rows = [
      ["Flask", "Web server, templates, routes, API responses"],
      ["Vosk", "Offline speech recognition for Arabic and English models"],
      ["sounddevice + scipy", "Microphone recording and WAV file generation"],
      ["gTTS + pyttsx3", "Online and offline text-to-speech fallback"],
      ["sqlite3 + json", "Local structured storage for commands and portal data"],
      ["pyserial", "Serial communication with the ESP32 controller"],
      ["threading", "Long-running robot tasks without freezing the web app"],
      ["pygame", "Playback of generated MP3 speech responses"],
    ];
    addBox(slide, { left: 110, top: 184, width: 1060, height: 416 });
    addText(slide, "Library", { left: 160, top: 210, width: 250, height: 30 }, { fontSize: 22, bold: true, color: colors.teal, alignment: "center" });
    addText(slide, "Role inside VOLT", { left: 450, top: 210, width: 620, height: 30 }, { fontSize: 22, bold: true, color: colors.teal, alignment: "center" });
    rows.forEach((row, i) => {
      const y = 254 + i * 40;
      if (i % 2 === 1) addBox(slide, { left: 140, top: y - 5, width: 1000, height: 32 }, "#F7FBFA", "#F7FBFA");
      addText(slide, row[0], { left: 160, top: y, width: 260, height: 24 }, { fontSize: 17, bold: true, alignment: "center" });
      addText(slide, row[1], { left: 470, top: y, width: 620, height: 24 }, { fontSize: 17 });
    });
  }

  // Slide 5
  {
    const slide = presentation.slides.add();
    slide.background.fill = colors.paper;
    addTitle(slide, "Flask Routes: Connecting the UI to Python", "Web Layer", 5);
    addCode(slide, `app = Flask(__name__)\n\n@app.route('/navigation')\ndef navigation_page():\n    return render_template('robot_navigation.html')\n\n@app.route('/go-to-location/<int:room_id>', methods=['POST'])\ndef go_to_location(room_id):\n    global is_robot_busy\n    if is_robot_busy:\n        return jsonify({\"status\": \"error\",\n                        \"message\": \"Robot is busy!\"})\n\n    is_robot_busy = True\n    threading.Thread(target=robot_task,\n                     args=(room_id,)).start()\n    return jsonify({\"status\": \"success\"})`, {
      left: 72,
      top: 184,
      width: 608,
      height: 420,
    }, "app.py - route/controller example", 12);
    addBox(slide, { left: 724, top: 184, width: 484, height: 420 });
    addText(slide, "What this code proves", { left: 760, top: 222, width: 410, height: 34 }, { fontSize: 27, bold: true, color: colors.teal, alignment: "center" });
    addBullet(slide, "Every page or action is mapped to a Python function.", 782, 292, 330, { height: 52, fontSize: 18 });
    addBullet(slide, "The navigation interface is served as an HTML template.", 782, 362, 330, { height: 52, fontSize: 18 });
    addBullet(slide, "The busy flag prevents two movement commands from running at once.", 782, 432, 330, { height: 62, fontSize: 18 });
    addBullet(slide, "A background thread lets the robot move while the web app remains responsive.", 782, 516, 330, { height: 62, fontSize: 18 });
  }

  // Slide 6
  {
    const slide = presentation.slides.add();
    slide.background.fill = colors.paper;
    addTitle(slide, "Startup Logic: Models and Simulation Mode", "Configuration", 6);
    addCode(slide, `if os.environ.get('ROBOT_PORT'):\n    ROBOT_PORT = os.environ['ROBOT_PORT']\nelif platform.system() == 'Windows':\n    ROBOT_PORT = 'COM4'\nelse:\n    ROBOT_PORT = None  # Simulation mode\n\nrobot = BluetoothRobot(port=ROBOT_PORT)\n\nMODEL_EN_PATH = os.path.join(BASE_DIR, 'vosk-model-en')\nMODEL_AR_PATH = os.path.join(BASE_DIR, 'vosk-model-ar')\n\nif os.path.exists(MODEL_EN_PATH):\n    vosk_model_en = Model(MODEL_EN_PATH)\nif os.path.exists(MODEL_AR_PATH):\n    vosk_model_ar = Model(MODEL_AR_PATH)`, {
      left: 72,
      top: 184,
      width: 640,
      height: 420,
    }, "app.py - startup configuration", 12);
    addInfoCard(slide, "Hardware-aware startup", "The backend detects the robot port automatically. If no ESP32 port is available, the system switches into simulation mode so the software can still be tested.", {
      left: 756,
      top: 190,
      width: 452,
      height: 176,
    }, colors.teal);
    addInfoCard(slide, "Speech model loading", "The application checks for both English and Arabic Vosk models at startup. This allows the same backend to support multilingual voice commands.", {
      left: 756,
      top: 402,
      width: 452,
      height: 176,
    }, colors.coral);
  }

  // Slide 7
  {
    const slide = presentation.slides.add();
    slide.background.fill = colors.paper;
    addTitle(slide, "SQLite: Commands, Settings, and Locations", "Data Layer", 7);
    addCode(slide, `conn = sqlite3.connect(DB_PATH)\ncursor = conn.cursor()\n\ncursor.execute('''CREATE TABLE IF NOT EXISTS windows_commands\n                  (id INTEGER PRIMARY KEY AUTOINCREMENT,\n                   question TEXT UNIQUE,\n                   answer TEXT)''')\n\ncursor.execute('''CREATE TABLE IF NOT EXISTS locations\n                  (id INTEGER PRIMARY KEY AUTOINCREMENT,\n                   name TEXT,\n                   description TEXT,\n                   password TEXT)''')\n\ncursor.execute('SELECT description FROM locations WHERE id = ?',\n               (room_id,))\nrow = cursor.fetchone()\ndesc = row[0] if row else \"Location not found\"`, {
      left: 72,
      top: 184,
      width: 640,
      height: 420,
    }, "app.py - database schema and query", 12);
    addBox(slide, { left: 756, top: 184, width: 452, height: 420 });
    addText(slide, "Why SQLite fits this project", { left: 792, top: 222, width: 380, height: 34 }, { fontSize: 25, bold: true, color: colors.teal, alignment: "center" });
    addBullet(slide, "It is lightweight and stored locally with the application.", 812, 302, 300, { height: 56 });
    addBullet(slide, "It stores chatbot commands, voice settings, portal data, and robot locations.", 812, 380, 300, { height: 72 });
    addBullet(slide, "Parameterized queries keep SQL values separated from query text.", 812, 474, 300, { height: 72 });
  }

  // Slide 8
  {
    const slide = presentation.slides.add();
    slide.background.fill = colors.paper;
    addTitle(slide, "Voice Pipeline: From Microphone to Text", "Speech Recognition", 8);
    addCode(slide, `fs = 16000\nseconds = 1.8\nrecording = sd.rec(int(seconds * fs),\n                   samplerate=fs,\n                   channels=1,\n                   dtype='int16')\nsd.wait()\nwavfile.write(filename, fs, recording)\n\nwith open(filename, \"rb\") as f:\n    audio_data = f.read()\n    if selected_lang == 'ar' and vosk_model_ar:\n        rec = KaldiRecognizer(vosk_model_ar, fs)\n    else:\n        rec = KaldiRecognizer(vosk_model_en, fs)\n\n    rec.AcceptWaveform(audio_data)\n    text_clean = json.loads(rec.FinalResult()).get('text', '')`, {
      left: 72,
      top: 184,
      width: 642,
      height: 420,
    }, "app.py - audio capture and Vosk", 12);
    addBox(slide, { left: 758, top: 184, width: 450, height: 420 });
    addText(slide, "Processing stages", { left: 794, top: 222, width: 378, height: 34 }, { fontSize: 27, bold: true, color: colors.teal, alignment: "center" });
    addBullet(slide, "Record short audio from the microphone.", 814, 300, 300, { height: 48 });
    addBullet(slide, "Save it as WAV so it can be processed reliably.", 814, 368, 300, { height: 56 });
    addBullet(slide, "Select the Arabic or English model based on user language.", 814, 444, 300, { height: 66 });
    addBullet(slide, "Convert the waveform into clean text for command matching.", 814, 530, 300, { height: 58 });
  }

  // Slide 9
  {
    const slide = presentation.slides.add();
    slide.background.fill = colors.paper;
    addTitle(slide, "Command Matching and Speech Response", "Interaction Logic", 9);
    addCode(slide, `response_text = \"Command not registered\"\n\nif text_clean:\n    cursor.execute('SELECT question, answer FROM windows_commands')\n    all_commands = cursor.fetchall()\n\n    for db_question, db_answer in all_commands:\n        q_clean = db_question.lower().strip()\n        if q_clean in text_clean or text_clean in q_clean:\n            response_text = db_answer\n            break\n\nhas_internet = check_internet()\nif has_internet:\n    python_speak_online_gtts(response_text, selected_lang)\nelse:\n    python_speak_pure_offline(response_text, selected_lang)`, {
      left: 72,
      top: 184,
      width: 642,
      height: 420,
    }, "app.py - command matching and speech response", 12);
    addBox(slide, { left: 758, top: 184, width: 450, height: 420 });
    addText(slide, "Decision flow", { left: 794, top: 222, width: 378, height: 34 }, { fontSize: 27, bold: true, color: colors.teal, alignment: "center" });
    addBullet(slide, "The recognized text is not answered directly.", 814, 300, 300, { height: 56 });
    addBullet(slide, "The backend searches stored command-answer pairs in SQLite.", 814, 378, 300, { height: 66 });
    addBullet(slide, "A matched answer becomes the robot response.", 814, 466, 300, { height: 54 });
    addBullet(slide, "gTTS is used online; pyttsx3 is the offline backup.", 814, 540, 300, { height: 54 });
  }

  // Slide 10
  {
    const slide = presentation.slides.add();
    slide.background.fill = colors.paper;
    addTitle(slide, "ESP32 Handshake: Command and Status", "Hardware Link", 10);
    addCode(slide, `def robot_task(room_id):\n    global is_robot_busy\n    is_robot_busy = True\n\n    robot.send(1)          # move to location\n    while is_robot_busy:\n        msg = robot.read()\n        if msg == \"2\":\n            break          # arrived\n\n    python_speak_pure_offline(desc, 'en')\n\n    robot.send(3)          # return home\n    while is_robot_busy:\n        msg = robot.read()\n        if msg == \"0\":\n            break          # returned\n\n# ESP32 replies: 2 = arrived, 0 = returned`, {
      left: 72,
      top: 184,
      width: 610,
      height: 420,
    }, "app.py + ESP32 communication protocol", 12);
    addBox(slide, { left: 724, top: 184, width: 484, height: 420 });
    addText(slide, "Final technical takeaway", { left: 760, top: 222, width: 410, height: 34 }, { fontSize: 27, bold: true, color: colors.teal, alignment: "center" });
    addBullet(slide, "Python acts as the central control layer.", 782, 300, 330, { height: 50 });
    addBullet(slide, "Flask exposes that control through a web interface.", 782, 370, 330, { height: 50 });
    addBullet(slide, "Vosk and TTS make the interaction voice-enabled.", 782, 440, 330, { height: 50 });
    addBullet(slide, "SQLite stores the robot knowledge, and ESP32 executes physical movement.", 782, 510, 330, { height: 70 });
  }

  for (const [index, slide] of presentation.slides.items.entries()) {
    const stem = `slide-${String(index + 1).padStart(2, "0")}`;
    await writeBlob(path.join(PREVIEW_DIR, `${stem}.png`), await presentation.export({ slide, format: "png", scale: 1 }));
    const layout = await slide.export({ format: "layout" });
    await fs.writeFile(path.join(LAYOUT_DIR, `${stem}.layout.json`), await layout.text());
  }
  await writeBlob(path.join(PREVIEW_DIR, "deck-montage.webp"), await presentation.export({ format: "webp", montage: true, scale: 1 }));

  const pptx = await PresentationFile.exportPptx(presentation);
  await pptx.save(FINAL_PPTX);

  await fs.writeFile(path.join(QA_DIR, "visual-qa.txt"), [
    "Visual QA checklist:",
    "- Rendered all 10 English slides to PNG and a montage.",
    "- Rewrote the deck in English rather than directly translating the Arabic copy.",
    "- Kept code snippets readable and tied to local project files.",
    "- Exported the final PPTX as editable shapes and text.",
  ].join("\n"));

  console.log(JSON.stringify({ finalPptx: FINAL_PPTX, previewDir: PREVIEW_DIR, qaDir: QA_DIR }, null, 2));
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
