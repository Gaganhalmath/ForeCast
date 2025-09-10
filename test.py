import tkinter as tk
from tkinter import messagebox
import threading
import requests
import time

# ------------------------------
# Config: Colors, fonts, sizes
# ------------------------------
BG_COLOR = "#0f0f12"
CARD_BG = "#14161a"
ACCENT = "#00ffff"   # fixed to valid 6-digit hex
TEXT_COLOR = "#f5f7fa"
MUTED = "#9aa3af"
ENTRY_BG = "#1e2127"
BTN_BG = "#0b0d10"
WARN = "#ff6b6b"

FONT_H1 = ("Consolas", 26, "bold")
FONT_H2 = ("Consolas", 18, "bold")
FONT_MD = ("Consolas", 13)
FONT_SM = ("Consolas", 11)

APP_WIDTH = 420
APP_HEIGHT = 640

# ------------------------------
# Weather code mapping
# ------------------------------
WEATHER_CODES = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Depositing rime fog", 51: "Light drizzle", 53: "Moderate drizzle",
    55: "Dense drizzle", 61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
    71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow",
    80: "Rain showers", 81: "Moderate rain showers", 82: "Violent rain showers",
    95: "Thunderstorm", 96: "Thunderstorm with slight hail", 99: "Thunderstorm with heavy hail"
}

# ------------------------------
# Helpers
# ------------------------------
def draw_vertical_gradient(canvas, x0, y0, x1, y1, start_hex, end_hex, steps=80):
    def hex_to_rgb(h):
        h = h.lstrip("#")  # strip '#' if present
        return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))
    def rgb_to_hex(rgb):
        return "#%02x%02x%02x" % rgb

    r1, g1, b1 = hex_to_rgb(start_hex)
    r2, g2, b2 = hex_to_rgb(end_hex)
    step = max(1, int((y1 - y0) / steps))
    for i, y in enumerate(range(y0, y1, step)):
        t = i / max(1, steps - 1)
        r = int(r1 + (r2 - r1) * t)
        g = int(g1 + (g2 - g1) * t)
        b = int(b1 + (b2 - b1) * t)
        canvas.create_rectangle(x0, y, x1, y + step, outline="", fill=rgb_to_hex((r, g, b)))

def rounded_rect(canvas, x1, y1, x2, y2, r=12, fill=CARD_BG):
    canvas.create_arc(x1, y1, x1+2*r, y1+2*r, start=90, extent=90, fill=fill, outline="")
    canvas.create_arc(x2-2*r, y1, x2, y1+2*r, start=0, extent=90, fill=fill, outline="")
    canvas.create_arc(x1, y2-2*r, x1+2*r, y2, start=180, extent=90, fill=fill, outline="")
    canvas.create_arc(x2-2*r, y2-2*r, x2, y2, start=270, extent=90, fill=fill, outline="")
    canvas.create_rectangle(x1+r, y1, x2-r, y2, fill=fill, outline="")
    canvas.create_rectangle(x1, y1+r, x2, y2-r, fill=fill, outline="")

def with_hover(widget, bg_normal, bg_hover, fg_normal=None, fg_hover=None):
    def on_enter(_):
        if fg_hover: widget.config(fg=fg_hover)
        widget.config(bg=bg_hover)
    def on_leave(_):
        if fg_normal: widget.config(fg=fg_normal)
        widget.config(bg=bg_normal)
    widget.bind("<Enter>", on_enter)
    widget.bind("<Leave>", on_leave)

def ease_out_cubic(t): return 1 - (1 - t) ** 3

# ------------------------------
# Networking
# ------------------------------
def get_location_from_ip():
    consent = messagebox.askyesno("Location Permission", "Allow this app to detect your city using your IP?")
    if not consent: return None
    try:
        res = requests.get("http://ip-api.com/json/").json()
        if res.get("status") == "success":
            return {"lat": res["lat"], "lon": res["lon"], "city": res["city"], "country": res["country"]}
    except:
        pass
    return None

def fetch_weather_openmeteo(lat, lon):
    url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current_weather=true"
    try:
        data = requests.get(url).json()
        if "current_weather" not in data: return None
        cw = data["current_weather"]
        return {
            "temp": cw["temperature"],
            "windspeed": cw["windspeed"],
            "condition": WEATHER_CODES.get(cw["weathercode"], "Unknown"),
        }
    except:
        return None

# ------------------------------
# App Class — Part 1
# ------------------------------
class WeatherApp:
    def __init__(self, root):
        self.root = root
        root.title("Weather — Neon")
        root.geometry(f"{APP_WIDTH}x{APP_HEIGHT}")
        root.configure(bg=BG_COLOR)
        root.resizable(False, False)

        # Background
        self.bg = tk.Canvas(root, width=APP_WIDTH, height=APP_HEIGHT, highlightthickness=0, bg=BG_COLOR)
        self.bg.place(x=0, y=0)
        draw_vertical_gradient(self.bg, 0, 0, APP_WIDTH, 180, "#071b2c", "#0f0f12")
        draw_vertical_gradient(self.bg, 0, APP_HEIGHT-220, APP_WIDTH, APP_HEIGHT, "#0f0f12", "#061017")

        # Title
        tk.Label(root, text="WEATHER", font=FONT_H1, bg=BG_COLOR, fg=ACCENT).pack(pady=(22, 10))

        # Input card
        self.card = tk.Canvas(root, width=APP_WIDTH-40, height=98, bg=BG_COLOR, highlightthickness=0)
        self.card.pack(pady=(8, 6))
        rounded_rect(self.card, 2, 2, APP_WIDTH-42, 96, r=16, fill=CARD_BG)
        self.card.create_text(18, 18, text="City", fill=MUTED, font=FONT_SM, anchor="w")

        self.city_var = tk.StringVar()
        self.entry = tk.Entry(root, textvariable=self.city_var, font=FONT_MD, bg=ENTRY_BG, fg=TEXT_COLOR,
                              insertbackground=ACCENT, relief="flat")
        self.entry.place(x=40, y=128, width=APP_WIDTH-160, height=34)
        self.entry.bind("<Return>", lambda _: self.get_weather_clicked())

        self.get_btn = tk.Button(root, text="GET", font=("Consolas", 12, "bold"),
                                 bg=BTN_BG, fg=ACCENT, relief="flat", cursor="hand2",
                                 command=self.get_weather_clicked)
        self.get_btn.place(x=APP_WIDTH-100, y=126, width=64, height=36)
        with_hover(self.get_btn, BTN_BG, "#121418", ACCENT, "#a6fff9")

        self.ip_btn = tk.Button(root, text="Use my location", font=FONT_SM,
                                bg=BG_COLOR, fg=MUTED, relief="flat", cursor="hand2",
                                command=self.use_ip_location)
        self.ip_btn.pack(pady=(2, 4))
                # Weather display labels
        self.location_lbl = tk.Label(root, text="Location: --", font=FONT_H2, bg=BG_COLOR, fg=TEXT_COLOR)
        self.temp_lbl = tk.Label(root, text="Temp: -- °C", font=("Consolas", 20, "bold"), bg=BG_COLOR, fg=ACCENT)
        self.cond_lbl = tk.Label(root, text="Condition: --", font=FONT_MD, bg=BG_COLOR, fg=TEXT_COLOR)
        self.wind_lbl = tk.Label(root, text="Wind: -- km/h", font=FONT_MD, bg=BG_COLOR, fg=TEXT_COLOR)

        self.location_lbl.pack(pady=6)
        self.temp_lbl.pack(pady=6)
        self.cond_lbl.pack(pady=6)
        self.wind_lbl.pack(pady=6)

        # Status bar
        self.status = tk.Label(root, text="", font=FONT_SM, bg=BG_COLOR, fg=MUTED)
        self.status.pack(pady=(4, 0))

        # Chat bar setup
        self.chat_height = 0
        self.chat_open = False
        self.chat_target_height = 120

        self.chat_frame = tk.Frame(root, bg=CARD_BG, height=0)
        self.chat_frame.pack(side="bottom", fill="x")
        self.chat_frame.pack_propagate(False)

        self.chat_entry = tk.Entry(self.chat_frame, font=FONT_MD, bg=ENTRY_BG, fg=TEXT_COLOR,
                                   insertbackground=ACCENT, relief="flat")
        self.chat_send = tk.Button(self.chat_frame, text="Send", font=FONT_SM,
                                   bg=BTN_BG, fg=ACCENT, relief="flat", cursor="hand2",
                                   command=self.fake_chat_send)
        with_hover(self.chat_send, BTN_BG, "#121418", ACCENT, "#a6fff9")

        # Layout inside chat frame
        pad = 10
        self.chat_entry.place(x=pad, y=pad, width=APP_WIDTH - 2*pad - 72, height=38)
        self.chat_send.place(x=APP_WIDTH - pad - 62, y=pad, width=62, height=38)

        # Chat toggle button
        self.chat_toggle = tk.Button(root, text="💬 Chat", font=("Consolas", 12, "bold"),
                                     bg=BTN_BG, fg=ACCENT, relief="flat", cursor="hand2",
                                     command=self.toggle_chat)
        with_hover(self.chat_toggle, BTN_BG, "#121418", ACCENT, "#a6fff9")
        self.chat_toggle.place(x=APP_WIDTH-100, y=APP_HEIGHT-48, width=72, height=32)

    # --------------------------
    # Logic methods
    # --------------------------
    def set_status(self, text, color=MUTED):
        self.status.config(text=text, fg=color)
        self.status.update_idletasks()

    def get_weather_clicked(self):
        city = self.city_var.get().strip()
        if not city:
            loc = get_location_from_ip()
            if not loc:
                self.set_status("Enter a city or allow IP location.", WARN)
                return
            self.update_weather(loc)
        else:
            try:
                geo = requests.get(
                    f"https://geocoding-api.open-meteo.com/v1/search?name={city}&count=1"
                ).json()
                if "results" in geo and geo["results"]:
                    loc = {
                        "lat": geo["results"][0]["latitude"],
                        "lon": geo["results"][0]["longitude"],
                        "city": geo["results"][0]["name"],
                        "country": geo["results"][0].get("country", "")
                    }
                    self.update_weather(loc)
                else:
                    self.set_status("City not found.", WARN)
            except:
                self.set_status("Error fetching location.", WARN)

    def use_ip_location(self):
        loc = get_location_from_ip()
        if loc:
            self.update_weather(loc)
        else:
            self.set_status("Could not detect location.", WARN)

    def update_weather(self, loc):
        self.set_status("Fetching weather…")
        threading.Thread(target=self._fetch_weather_thread, args=(loc,), daemon=True).start()

    def _fetch_weather_thread(self, loc):
        weather = fetch_weather_openmeteo(loc["lat"], loc["lon"])
        self.root.after(0, self._update_weather_ui, loc, weather)

    def _update_weather_ui(self, loc, weather):
        if not weather:
            self.set_status("Weather data not found.", WARN)
            return
        self.location_lbl.config(text=f"Location: {loc['city']}, {loc.get('country','')}")
        self.temp_lbl.config(text=f"Temp: {weather['temp']} °C")
        self.cond_lbl.config(text=f"Condition: {weather['condition']}")
        self.wind_lbl.config(text=f"Wind: {weather['windspeed']} km/h")
        self.set_status("Updated.", ACCENT)

    # --------------------------
    # Chat bar animation
    # --------------------------
    def toggle_chat(self):
        if self.chat_open:
            self.collapse_chat()
        else:
            self.expand_chat()

    def expand_chat(self):
        self.chat_open = True
        self.animate_chat(True)

    def collapse_chat(self):
        self.chat_open = False
        self.animate_chat(False)

    def animate_chat(self, opening, duration=220):
        start_h = self.chat_height
        end_h = self.chat_target_height if opening else 0
        start_t = time.time()

        def step():
            t = min(1, (time.time() - start_t) * 1000 / duration)
            e = ease_out_cubic(t)
            new_h = int(start_h + (end_h - start_h) * e)
            self.chat_height = new_h
            self.chat_frame.config(height=new_h)
            self.chat_toggle.place_configure(y=APP_HEIGHT - 48 - new_h)
            if t < 1:
                self.root.after(12, step)
        step()

    def fake_chat_send(self):
        msg = self.chat_entry.get().strip()
        if not msg:
            return
        if msg.lower().startswith("weather in "):
            city = msg[11:].strip()
            self.city_var.set(city)
            self.get_weather_clicked()
        else:
            self.set_status("Tip: try 'Weather in Dharwad'")
        self.chat_entry.delete(0, tk.END)

# ------------------------------
# Run the app
# ------------------------------
if __name__ == "__main__":
    root = tk.Tk()
    app = WeatherApp(root)
    root.mainloop()