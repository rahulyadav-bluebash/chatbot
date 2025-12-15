import requests
import os
from dotenv import load_dotenv

load_dotenv()

OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")

def get_weather(city: str) -> str:
    if not OPENWEATHER_API_KEY:
        return "Weather service is not configured. Please set OPENWEATHER_API_KEY."
    
    try:
        url = "https://api.openweathermap.org/data/2.5/weather"
        params = {
            "q": city,
            "appid": OPENWEATHER_API_KEY,
            "units": "metric",
            "lang": "en"
        }
        
        response = requests.get(url, params=params, timeout=10)
        data = response.json()
        
        if response.status_code == 200:
            temperature = data["main"]["temp"]
            feels_like = data["main"]["feels_like"]
            humidity = data["main"]["humidity"]
            pressure = data["main"]["pressure"]
            weather_desc = data["weather"][0]["description"].title()
            city_name = data["name"]
            country = data["sys"]["country"]
            wind_speed = data["wind"]["speed"]
            
            response_text = (
                f"🌤️ **Weather in {city_name}, {country}:**\n\n"
                f"• **Condition:** {weather_desc}\n"
                f"• **Temperature:** {temperature}°C (Feels like {feels_like}°C)\n"
                f"• **Humidity:** {humidity}%\n"
                f"• **Pressure:** {pressure} hPa\n"
                f"• **Wind Speed:** {wind_speed} m/s\n"
            )
            
            if temperature > 30:
                response_text += "\n🔥 It's hot outside! Stay hydrated and wear light clothing."
            elif temperature < 10:
                response_text += "\n❄️ It's cold! Make sure to wear warm clothing."
            else:
                response_text += "\n😊 Enjoy the pleasant weather!"
            
            return response_text
        
        elif response.status_code == 404:
            return f"❌ Sorry, I couldn't find weather information for '{city}'. Please check the city name and try again."
        elif response.status_code == 401:
            return "🔑 Weather API key is invalid. Please contact administrator."
        else:
            return f"⚠️ Sorry, I'm having trouble accessing weather information (Error: {response.status_code}). Please try again later."
    
    except requests.exceptions.Timeout:
        return "⏱️ Weather service is taking too long to respond. Please try again."
    except requests.exceptions.ConnectionError:
        return "🔌 Cannot connect to weather service. Please check your internet connection."
    except Exception as e:
        print(f"Weather API error: {e}")
        return "❌ Sorry, I encountered an error while fetching weather data. Please try again."

async def get_weather_async(city: str) -> str:
    return get_weather(city)

def validate_weather_api():
    if not OPENWEATHER_API_KEY or OPENWEATHER_API_KEY == "your-openweather-api-key":
        return False, "Weather API key is not configured"
    return True, "Weather API is configured"