"""Джарвис: запустите этот файл и откройте страницу в Chrome или Edge (Windows, Mac, Linux)."""
import ctypes
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import urllib.request
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote_plus

PORT = 8765
HOST = f"127.0.0.1:{PORT}"
TOKEN = secrets.token_hex(16)  # чужие сайты не смогут отдавать команды


PAY_LINK = ""  # сюда вставьте ссылку на оплату от платёжного сервиса


def key(code, times=1):
    for _ in range(times):
        ctypes.windll.user32.keybd_event(code, 0, 0, 0)
        ctypes.windll.user32.keybd_event(code, 0, 2, 0)


MODEL = "gemma4:e2b"  # бесплатная нейросеть, работает на вашем компьютере
HISTORY = []
SYSTEM = ("Ты Джарвис, голосовой помощник. Отвечай по-русски, коротко, 1-3 предложения, "
          "без разметки и эмодзи. Говори живо и естественно, обращайся к хозяину «сэр». "
          "Ты не управляешь компьютером: не говори, что что-то открыл или сделал. "
          "Если не знаешь ответа, так и скажи.")


MEMORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis_memory.json")
try:
    with open(MEMORY_FILE, encoding="utf-8") as file:
        FACTS = json.load(file)
except (OSError, ValueError):
    FACTS = []


def save_memory():
    with open(MEMORY_FILE, "w", encoding="utf-8") as file:
        json.dump(FACTS, file, ensure_ascii=False)


def ask(question):
    message = {"role": "user", "content": question}
    body = {"model": MODEL, "stream": False, "think": False,
            "messages": [{"role": "system", "content": SYSTEM + " Хозяин просил запомнить: " + "; ".join(FACTS)},
                         *HISTORY, message]}
    request = urllib.request.Request("http://127.0.0.1:11434/api/chat", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            answer = json.load(response)["message"]["content"].strip()
    except OSError:
        return "Нейросеть не отвечает. Проверьте, что Ollama запущена и модель скачана."
    HISTORY.extend([message, {"role": "assistant", "content": answer}])
    del HISTORY[:-10]
    return answer


MAC = sys.platform == "darwin"
WINDOWS = sys.platform == "win32"
# программы: имя в Windows -> (Mac, Linux)
OTHER = {"chrome": ("Google Chrome", "google-chrome"), "msedge": ("Microsoft Edge", "microsoft-edge"),
         "yandex": ("Yandex", "yandex-browser"), "notepad.exe": ("TextEdit", "gnome-text-editor"),
         "calc.exe": ("Calculator", "gnome-calculator"), "explorer.exe": ("Finder", "nautilus"),
         "taskmgr.exe": ("Activity Monitor", "gnome-system-monitor")}


def launch(exe):
    if WINDOWS:
        if exe == "yandex":
            exe = os.path.expandvars(r"%LOCALAPPDATA%\Yandex\YandexBrowser\Application\browser.exe")
        os.startfile(exe)
    elif MAC:
        subprocess.run(["open", "-a", OTHER[exe][0]], check=True)
    else:
        subprocess.Popen([OTHER[exe][1]])


def system(action):
    if WINDOWS:
        if action == "louder": key(0xAF, 5)
        elif action == "quieter": key(0xAE, 5)
        elif action == "mute": key(0xAD)
        elif action == "play": key(0xB3)
        elif action == "lock": ctypes.windll.user32.LockWorkStation()
        elif action == "sleep": ctypes.windll.powrprof.SetSuspendState(0, 0, 0)
        return
    volume = "set volume output volume ((output volume of (get volume settings)) {} 10)"
    mac = {"louder": ["osascript", "-e", volume.format("+")],
           "quieter": ["osascript", "-e", volume.format("-")],
           "mute": ["osascript", "-e", "set volume output muted (not (output muted of (get volume settings)))"],
           "lock": ["pmset", "displaysleepnow"], "sleep": ["pmset", "sleepnow"]}
    linux = {"louder": ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "+10%"],
             "quieter": ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "-10%"],
             "mute": ["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"],
             "play": ["playerctl", "play-pause"],
             "lock": ["loginctl", "lock-session"], "sleep": ["systemctl", "suspend"]}
    command = (mac if MAC else linux).get(action)
    if not command:
        raise OSError("на этой системе такой команды пока нет")
    subprocess.run(command, check=True)


# свои игры: "как вы называете": "ссылка"
# Roblox: roblox://experiences/start?placeId=НОМЕР   (номер есть в адресе страницы игры)
# Steam:  steam://rungameid/НОМЕР
GAMES = {
    "дота": "steam://rungameid/570",
    "кс": "steam://rungameid/730",
}


def run(text):
    """Выполняет только команды из этого списка."""
    t = text.lower().replace("ё", "е").strip(" .!?,")
    m = re.match(r"\s*запомни[\s,:]+(?:что\s+)?(.+)", text, re.I)
    if m:
        FACTS.append(m[1])
        save_memory()
        return "Запомнил, сэр"
    if t == "что ты помнишь":
        return "; ".join(FACTS) or "Пока ничего, сэр"
    if t in ("забудь все", "очисти память"):
        FACTS.clear()
        HISTORY.clear()
        save_memory()
        return "Память очищена, сэр"
    sites = {"ютуб": "https://youtube.com", "youtube": "https://youtube.com",
             "роблокс": "https://roblox.com", "roblox": "https://roblox.com",
             "гугл": "https://google.com"}
    apps = {"блокнот": "notepad.exe", "калькулятор": "calc.exe",
            "проводник": "explorer.exe", "диспетчер задач": "taskmgr.exe"}

    m = re.match(r"(найди|поищи)\s+(.+)", t)
    if m:
        webbrowser.open("https://google.com/search?q=" + quote_plus(m[2]))
        return "Ищу " + m[2]
    m = re.match(r"(?:включи|запусти)\s+(игру\s+)?(.+)", t)
    if m and (m[1] or m[2] in GAMES):
        if m[2] in GAMES:
            webbrowser.open(GAMES[m[2]])
            return "Запускаю " + m[2]
        webbrowser.open("https://www.roblox.com/discover#/?Keyword=" + quote_plus(m[2]))
        return "Открываю поиск игры " + m[2] + " в Roblox. Нажмите на неё"
    if t.startswith("откр"):
        browsers = {"яндекс": "yandex", "yandex": "yandex", "хром": "chrome", "chrome": "chrome",
                    "эдж": "msedge", "едж": "msedge", "edge": "msedge"}
        for name, exe in browsers.items():
            if name in t:
                launch(exe)
                return "Открываю браузер"
        for name, url in sites.items():
            if name in t:
                webbrowser.open(url)
                return "Открываю"
        for name, exe in apps.items():
            if name in t:
                launch(exe)
                return "Открываю " + name
    if t in ("громче", "сделай громче"):
        system("louder")
        return "Делаю громче"
    if t in ("тише", "сделай тише"):
        system("quieter")
        return "Делаю тише"
    if t in ("выключи звук", "включи звук"):
        system("mute")
        return "Переключил звук"
    if t in ("пауза", "поставь паузу", "поставь на паузу", "стоп видео", "продолжи", "продолжи видео"):
        system("play")
        return "Готово"
    if t in ("спящий режим", "усыпи компьютер", "усыпи комп", "отключи комп", "отключи компьютер",
             "переведи комп в спящий режим", "переведи компьютер в спящий режим"):
        threading.Timer(4, system, ["sleep"]).start()
        return "Перехожу в спящий режим"
    if t in ("время", "сколько времени", "который час"):
        return "Сейчас " + datetime.now().strftime("%H:%M")
    if t in ("заблокируй", "заблокируй компьютер", "заблокируй комп"):
        system("lock")
        return "Блокирую компьютер"
    return ask(text)


PAGE = """<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Джарвис</title>
<style>
body{margin:0;min-height:100vh;background:#0a2233;color:#e6f6ff;font:18px/1.5 "Segoe UI",sans-serif;
display:flex;flex-direction:column;align-items:center;gap:20px;padding:40px 16px;box-sizing:border-box}
h1{font-weight:300;margin:0;font-size:44px}
button{width:200px;height:200px;border-radius:50%;border:10px double #5fd4ff;background:#0f3450;
color:inherit;font:inherit;cursor:pointer}
button.on{background:#14628c;box-shadow:0 0 60px #5fd4ff}
form{display:flex;gap:8px;width:min(480px,100%)}
input{flex:1;min-width:0;padding:12px;font:inherit;border:1px solid #5fd4ff;border-radius:6px;background:#0f3450;color:inherit}
#log{width:min(480px,100%)}
details{width:min(480px,100%)}summary{cursor:pointer}a{color:#5fd4ff}
#hello{position:fixed;inset:0;z-index:2;background:radial-gradient(circle,#14628c,#06131d 65%);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:28px;text-align:center}
#hello[hidden]{display:none}
.core{width:150px;height:150px;border-radius:50%;border:6px dashed #5fd4ff;box-shadow:0 0 70px #5fd4ff;animation:spin 9s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
@media (prefers-reduced-motion:reduce){.core{animation:none}}
#go{width:auto;height:auto;border-radius:40px;border:0;padding:16px 34px;background:#5fd4ff;color:#06131d}
p.hint{color:#9cc6dc;text-align:center;max-width:480px}
</style>
<div id="hello"><div class="core"></div><h2 id="greet"></h2><button id="go">Включить Джарвиса</button></div>
<h1>Джарвис</h1>
<button id="mic">Начать слушать</button>
<p class="hint">Скажите: «Джарвис, открой ютуб», «Джарвис, сделай громче», «Джарвис, найди карты Roblox»</p>
<form id="f"><input id="cmd" placeholder="Или напишите команду" aria-label="Команда"></form>
<div id="log" aria-live="polite"></div>
<details><summary>Помощь</summary>
<p>Нажмите «Начать слушать» и начинайте фразу со слова «Джарвис»: «открой Яндекс», «открой блокнот», «найди карты Roblox», «сделай громче», «который час» или любой вопрос.</p>
<p>Если нет ответов на вопросы, запустите Ollama. Если не слышит, проверьте микрофон и откройте Chrome или Edge.</p>
</details>
<details><summary>Джарвис Плюс</summary>
<p>Поддержите проект и получите версию Плюс.</p>
<p><a id="buy" href="__PAY__" target="_blank" rel="noopener">Купить Плюс</a></p>
</details>
<script>
document.getElementById("buy").onclick = e => {
  if(!e.target.getAttribute("href")){ e.preventDefault(); log("Оплата пока не подключена."); }
};
const log = s => { const p = document.createElement("p"); p.textContent = s; document.getElementById("log").prepend(p); };
let listening = false, speaking = false, rec, waitUntil = 0;
function say(s){
  speaking = true; if(rec) rec.abort();
  const u = new SpeechSynthesisUtterance(s); u.lang = "ru-RU";
  const ru = speechSynthesis.getVoices().filter(v => v.lang.startsWith("ru"));
  const best = ru.find(v => /natural/i.test(v.name)) || ru.find(v => /google/i.test(v.name)) || ru[0];
  if(best) u.voice = best;
  u.onend = u.onerror = () => { speaking = false; start(); };
  speechSynthesis.speak(u);
}
async function send(text){
  log("Вы: " + text);
  if(/^(включи|запусти|откр|найди|поищи|заблокируй|громче|тише|сделай (громче|тише)|выключи звук|включи звук|пауза|поставь|продолжи|стоп видео|спящий|усыпи|отключи|переведи)/i.test(text.trim())){
    if(!confirm("Разрешить Джарвису выполнить: " + text + "?")){ log("Отменено."); return; }
  }
  try{
    const r = await fetch("/cmd", {method:"POST", headers:{"X-Token":"__TOKEN__"}, body:JSON.stringify({text})});
    const a = (await r.json()).answer; log("Джарвис: " + a); say(a);
  }catch(e){ log("Нет связи. Проверьте, что jarvis.py запущен, и обновите страницу."); }
}
function start(){ if(listening && !speaking) try{ rec.start(); }catch(e){} }
const mic = document.getElementById("mic");
mic.onclick = () => {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if(!SR) return log("Откройте страницу в Chrome или Edge.");
  if(!rec){
    rec = new SR(); rec.lang = "ru-RU";
    rec.onresult = e => {
      const t = e.results[0][0].transcript;
      const m = t.match(/(джарвис|jarvis)[\\s,.!]*(.*)/i);
      if(m && m[2]){ waitUntil = 0; send(m[2]); }
      else if(m){ waitUntil = Date.now() + 10000; log("Джарвис: Да, сэр"); say("Да, сэр"); }
      else if(Date.now() < waitUntil){ waitUntil = 0; send(t); }
    };
    rec.onerror = e => { if(e.error === "not-allowed"){ listening = false; mic.className = ""; mic.textContent = "Начать слушать"; log("Разрешите доступ к микрофону."); } };
    rec.onend = () => setTimeout(start, 300);
  }
  listening = !listening;
  mic.className = listening ? "on" : "";
  mic.textContent = listening ? "Слушаю" : "Начать слушать";
  listening ? start() : rec.abort();
};
document.getElementById("f").onsubmit = e => {
  e.preventDefault(); const c = document.getElementById("cmd");
  if(c.value.trim()) send(c.value); c.value = "";
};
const h = new Date().getHours();
const greet = (h < 5 ? "Доброй ночи" : h < 12 ? "Доброе утро" : h < 18 ? "Добрый день" : "Добрый вечер") + ", сэр";
document.getElementById("greet").textContent = greet;
document.getElementById("go").onclick = () => {
  document.getElementById("hello").hidden = true;
  mic.onclick();
  say(greet + ". Я готов.");
};
</script></html>""".replace("__TOKEN__", TOKEN).replace("__PAY__", PAY_LINK)


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body, kind):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get("Host") != HOST:
            return self.reply(403, "нет", "text/plain")
        self.reply(200, PAGE, "text/html")

    def do_POST(self):
        if self.headers.get("Host") != HOST or self.headers.get("X-Token") != TOKEN:
            return self.reply(403, "нет", "text/plain")
        size = int(self.headers.get("Content-Length", 0))
        try:
            text = json.loads(self.rfile.read(size))["text"]
            answer = run(text)
            if answer.startswith(("Открываю", "Запускаю", "Ищу", "Делаю", "Переключил", "Готово", "Блокирую", "Перехожу")):
                answer = "Да, сэр. " + answer
        except Exception as error:
            answer = f"Не получилось: {error}"
        self.reply(200, json.dumps({"answer": answer}), "application/json")

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Джарвис работает: http://{HOST}  (закрыть: Ctrl+C)")
    threading.Timer(1, webbrowser.open, [f"http://{HOST}"]).start()
    server.serve_forever()
