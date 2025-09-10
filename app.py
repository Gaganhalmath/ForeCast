import requests
import tkinter as tk

class WeatherApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Python Weather App - Day 1")
        self.geometry("400x450")

        self.city_label = tk.Label(self, text="Detecting location...", font=("Arial", 16))
        self.city_label.pack(pady=20)

        self.weather_label = tk.Label(self, text="", font=("Arial", 14))
        self.weather_label.pack(pady=10)

        self.forecast_label = tk.Label(self, text="", font=("Arial", 12), justify=tk.LEFT)
        self.forecast_label.pack(pady=10)

        self.after(100, self.detect_location)

    def detect_location(self):
        try:
            response = requests.get("http://ip-api.com/json/")
            data = response.json()
            city = data.get("city")
            lat = data.get("lat")
            lon = data.get("lon")

            if city and lat and lon:
                self.city_label.config(text=f"Location: {city}")
                self.fetch_weather(lat, lon)
            else:
                self.city_label.config(text="Could not detect location")
        except Exception:
            self.city_label.config(text="Error detecting location")

    def fetch_weather(self, lat, lon):
        try:
            url = (
                f"https://api.open-meteo.com/v1/forecast?"
                f"latitude={lat}&longitude={lon}&current_weather=true"
                f"&hourly=temperature_2m&timezone=auto"
            )
            response = requests.get(url)
            data = response.json()

            current = data.get("current_weather", {})
            temp = current.get("temperature")
            windspeed = current.get("windspeed")

            hourly_temps = data.get("hourly", {}).get("temperature_2m", [])
            hourly_times = data.get("hourly", {}).get("time", [])

            if temp is not None:
                text = f"Current Temp: {temp}°C\nWind Speed: {windspeed} km/h"
                self.weather_label.config(text=text)
            else:
                self.weather_label.config(text="Weather data unavailable")

            forecast_text = "Hourly Forecast:\n"
            for time, temp in zip(hourly_times[:12], hourly_temps[:12]):
                forecast_text += f"{time[-5:]}: {temp}°C\n"
            self.forecast_label.config(text=forecast_text)

        except Exception:
            self.weather_label.config(text="Error fetching weather data")


if __name__ == "__main__":
    app = WeatherApp()
    app.mainloop()
