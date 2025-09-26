import tkinter as tk
from tkinter import messagebox
import threading
import requests
import time
import spacy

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
    # Add the 'daily' parameter to request a 7-day forecast from the API
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
           f"&current_weather=true&daily=weathercode,temperature_2m_max,temperature_2m_min&timezone=auto")
    try:
        data = requests.get(url).json()
        if "current_weather" not in data: return None
        cw = data["current_weather"]
        daily = data.get("daily", {})
        return {
            "temp": cw["temperature"],
            "windspeed": cw["windspeed"],
            "condition": WEATHER_CODES.get(cw["weathercode"], "Unknown"),
            # Nest the forecast data for easy access
            "forecast": {
                "time": daily.get("time", []),
                "temp_max": daily.get("temperature_2m_max", []),
                "temp_min": daily.get("temperature_2m_min", []),
                "code": daily.get("weathercode", []),
            }
        }
    except requests.exceptions.RequestException as e:
        print(f"Network error: {e}")
        return None

# ------------------------------
# App Class — Part 1
# ------------------------------
class WeatherApp:
    def __init__(self, root):
        self.root = root
        root.title("Weather — Neon")
        root.geometry(f"{APP_WIDTH}x{APP_HEIGHT}")
        root.minsize(APP_WIDTH, APP_HEIGHT) # Set a minimum size
        root.configure(bg=BG_COLOR)
        root.resizable(True, True) # Allow resizing

        # --- NLP Model Loading ---
        self.nlp = None
        try:
            # Load the small English model for spaCy
            self.nlp = spacy.load("en_core_web_sm")
        except OSError:
            print("spaCy model 'en_core_web_sm' not found.")
            print("Please run: python -m spacy download en_core_web_sm")

        # Background
        self.bg = tk.Canvas(root, highlightthickness=0, bg=BG_COLOR)
        self.bg.place(x=0, y=0, relwidth=1, relheight=1) # Use relative placement
        self.redraw_gradients() # Initial draw
        self.bg.bind("<Configure>", self.on_resize) # Redraw on resize

        # --- Main Content Frame ---
        # This frame will hold everything except the bottom chat bar
        main_frame = tk.Frame(root, bg=BG_COLOR)
        main_frame.pack(side="top", fill="both", expand=True)

        # --- Chat Bar Setup (moved before main content so it's at the bottom) ---
        self.chat_frame = tk.Frame(root, bg=CARD_BG, height=0)
        self.chat_frame.pack(side="bottom", fill="x")
        self.chat_frame.pack_propagate(False)

        # --- UI Elements are now packed into main_frame ---
        # Title
        tk.Label(main_frame, text="WEATHER", font=FONT_H1, bg=BG_COLOR, fg=ACCENT).pack(pady=(22, 10))

        # Input card
        card_frame = tk.Frame(main_frame, bg=BG_COLOR)
        card_frame.pack(pady=(8, 6), padx=20, fill="x")

        tk.Label(card_frame, text="City", font=FONT_SM, bg=BG_COLOR, fg=MUTED).pack(anchor="w", padx=4)

        input_subframe = tk.Frame(card_frame, bg=CARD_BG)
        input_subframe.pack(fill="x")
        
        self.city_var = tk.StringVar()
        self.entry = tk.Entry(input_subframe, textvariable=self.city_var, font=FONT_MD, bg=ENTRY_BG, fg=TEXT_COLOR,
                              insertbackground=ACCENT, relief="flat")
        self.entry.pack(side="left", fill="x", expand=True, padx=(10, 5), pady=10, ipady=4)
        self.entry.bind("<Return>", lambda _: self.get_weather_clicked())

        self.get_btn = tk.Button(input_subframe, text="GET", font=("Consolas", 12, "bold"),
                                 bg=BTN_BG, fg=ACCENT, relief="flat", cursor="hand2",
                                 command=self.get_weather_clicked)
        self.get_btn.pack(side="right", padx=(0, 10), pady=10, ipadx=5, ipady=3)
        with_hover(self.get_btn, BTN_BG, "#121418", ACCENT, "#a6fff9")

        self.ip_btn = tk.Button(main_frame, text="Use my location", font=FONT_SM,
                                bg=BG_COLOR, fg=MUTED, relief="flat", cursor="hand2",
                                command=self.use_ip_location)
        self.ip_btn.pack(pady=(2, 4))
        # Weather display labels
        self.location_lbl = tk.Label(main_frame, text="Location: --", font=FONT_H2, bg=BG_COLOR, fg=TEXT_COLOR)
        self.temp_lbl = tk.Label(main_frame, text="Temp: -- °C", font=("Consolas", 20, "bold"), bg=BG_COLOR, fg=ACCENT)
        self.cond_lbl = tk.Label(main_frame, text="Condition: --", font=FONT_MD, bg=BG_COLOR, fg=TEXT_COLOR)
        self.wind_lbl = tk.Label(main_frame, text="Wind: -- km/h", font=FONT_MD, bg=BG_COLOR, fg=TEXT_COLOR)

        self.location_lbl.pack(pady=6)
        self.temp_lbl.pack(pady=6)
        self.cond_lbl.pack(pady=6)
        self.wind_lbl.pack(pady=6)

        # --- Forecast Display ---
        self.forecast_frame = tk.Frame(main_frame, bg=BG_COLOR)
        self.forecast_frame.pack(pady=(10, 0), fill="x", padx=20)

        self.forecast_widgets = []
        for i in range(5):
            # Using a Canvas for rounded corners on each forecast item
            day_canvas = tk.Canvas(self.forecast_frame, bg=BG_COLOR, height=30, highlightthickness=0)
            day_canvas.pack(fill="x", pady=2) # This will now resize horizontally
            # The rounded_rect will be drawn dynamically in the update UI method

            day_lbl = tk.Label(day_canvas, text="Day", font=FONT_SM, bg=CARD_BG, fg=TEXT_COLOR, width=10, anchor="w")
            day_lbl.place(x=10, y=5)

            temp_lbl = tk.Label(day_canvas, text="H:--° L:--°", font=FONT_SM, bg=CARD_BG, fg=MUTED, width=12, anchor="e")
            temp_lbl.pack(side="right", padx=10) # Use pack for better alignment

            self.forecast_widgets.append({"day": day_lbl, "temp": temp_lbl, "canvas": day_canvas})

        # Status bar
        self.status = tk.Label(main_frame, text="", font=FONT_SM, bg=BG_COLOR, fg=MUTED)
        self.status.pack(pady=(4, 0), side="bottom")

        # Chat bar content
        self.chat_height = 0
        self.chat_open = False
        self.chat_target_height = 120

        self.chat_entry = tk.Entry(self.chat_frame, font=FONT_MD, bg=ENTRY_BG, fg=TEXT_COLOR,
                                   insertbackground=ACCENT, relief="flat")
        self.chat_send = tk.Button(self.chat_frame, text="Send", font=FONT_SM,
                                   bg=BTN_BG, fg=ACCENT, relief="flat", cursor="hand2",
                                   command=self.fake_chat_send)
        with_hover(self.chat_send, BTN_BG, "#121418", ACCENT, "#a6fff9")

        # Layout inside chat frame
        self.chat_send.pack(side="right", padx=10, pady=10, ipady=4)
        self.chat_entry.pack(side="left", fill="x", expand=True, padx=10, pady=10, ipady=4)

        # --- Bottom Bar for Chat Toggle ---
        bottom_bar = tk.Frame(root, bg=BG_COLOR)
        bottom_bar.pack(side="bottom", fill="x", pady=(0, 5))

        self.chat_toggle = tk.Button(bottom_bar, text="💬 Chat", font=("Consolas", 12, "bold"),
                                     bg=BTN_BG, fg=ACCENT, relief="flat", cursor="hand2",
                                     command=self.toggle_chat)
        with_hover(self.chat_toggle, BTN_BG, "#121418", ACCENT, "#a6fff9")
        self.chat_toggle.pack(side="right", padx=20)

    # --------------------------
    # Logic methods
    # --------------------------
    def on_resize(self, event):
        # Debounce resize event to avoid excessive redraws
        if hasattr(self, '_after_id'):
            self.root.after_cancel(self._after_id)
        self._after_id = self.root.after(100, self.redraw_gradients)

    def redraw_gradients(self):
        self.bg.delete("all")
        draw_vertical_gradient(self.bg, 0, 0, self.root.winfo_width(), 180, "#071b2c", "#0f0f12")
        draw_vertical_gradient(self.bg, 0, self.root.winfo_height()-220, self.root.winfo_width(), self.root.winfo_height(), "#0f0f12", "#061017")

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

        # Update the 5-day forecast display
        forecast_data = weather.get("forecast")
        if forecast_data:
            # Use today's date to determine day names (e.g., "Today", "Tomorrow", "Wed")
            today = time.strptime(forecast_data["time"][0], "%Y-%m-%d").tm_wday
            day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

            for i in range(5):
                if i < len(forecast_data["time"]):
                    day_widget = self.forecast_widgets[i]
                    canvas = day_widget["canvas"]
                    rounded_rect(canvas, 0, 0, canvas.winfo_width(), 30, r=8, fill=CARD_BG)
                    day_widget["canvas"].pack(fill="x", pady=2) # Make it visible
                    day_name = "Today" if i == 0 else "Tomorrow" if i == 1 else day_names[(today + i) % 7]
                    day_widget["day"].config(text=day_name)
                    temp_max = forecast_data["temp_max"][i]
                    temp_min = forecast_data["temp_min"][i]
                    day_widget["temp"].config(text=f"H:{temp_max}° L:{temp_min}°")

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
            self.chat_frame.config(height=new_h) # Only change the frame height
            if t < 1:
                self.root.after(12, step)
        step()

    def fake_chat_send(self):
        msg = self.chat_entry.get().strip()
        if not msg:
            return
        city = None

        # --- This is NLP Logic to find a city (Attempt 1) ---
        if self.nlp:
            doc = self.nlp(msg)
            # This Checks for weather-related intent keywords
            intent_keywords = {"weather", "forecast", "temperature", "temp", "how's"}
            has_intent = any(token.lemma_.lower() in intent_keywords for token in doc)

            if has_intent:
                # Find a geopolitical entity (GPE), which includes cities/countries
                for ent in doc.ents:
                    if ent.label_ == "GPE":
                        city = ent.text
                        break # Use the first city found

        # --- Fallback to simple string check (Attempt 2) ---
        if not city and msg.lower().startswith("weather in "):
            city = msg[11:].strip()

        if city:
            self.city_var.set(city) # Update the entry box
            self.get_weather_clicked() # Trigger the search
        else:
            # Fallback if no city is found by either method
            self.set_status("Tip: try 'What's the weather in London?'")

        self.chat_entry.delete(0, tk.END)

# ------------------------------
# Run the app
# ------------------------------
if __name__ == "__main__":
    root = tk.Tk()
    app = WeatherApp(root)
    root.mainloop()