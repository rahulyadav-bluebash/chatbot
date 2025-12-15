import os
import time
import json
from typing import Optional, Dict, Any
from dotenv import load_dotenv
import requests
from openai import OpenAI
import logging

load_dotenv()

logger = logging.getLogger(__name__)

class ChatChain:
    def __init__(self, embedding_manager=None):
        self.embedding_manager = embedding_manager
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    
    async def get_response(
        self, 
        message: str, 
        topic: str = "general", 
        use_rag: bool = True,
        temperature: float = 0.7,
        max_tokens: int = 1000,
        stream: bool = False
    ) -> Dict[str, Any]:
        """Get AI response for message"""
        start_time = time.time()
        
        # Check for weather query
        weather_result = await self._check_weather_query(message)
        if weather_result:
            processing_time = time.time() - start_time
            weather_result["metadata"]["processing_time"] = round(processing_time, 2)
            return weather_result
        
        # Prepare system message
        system_message = self._create_system_prompt(topic, use_rag, message)
        
        # Get AI response
        try:
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": system_message},
                    {"role": "user", "content": message}
                ],
                temperature=temperature,
                max_tokens=max_tokens
            )
            
            response_text = response.choices[0].message.content
            tokens_used = response.usage.total_tokens
            processing_time = time.time() - start_time
            
            return {
                "response": response_text,
                "metadata": {
                    "model": "gpt-3.5-turbo",
                    "temperature": temperature,
                    "tokens_used": tokens_used,
                    "processing_time": round(processing_time, 2),
                    "has_rag_context": use_rag and self.embedding_manager is not None,
                    "has_weather": False
                }
            }
            
        except Exception as e:
            logger.error(f"AI response error: {e}")
            return {
                "response": self._handle_api_error(e),
                "metadata": {
                    "error": str(e),
                    "processing_time": round(time.time() - start_time, 2)
                }
            }
    
    async def _check_weather_query(self, message: str) -> Optional[Dict[str, Any]]:
        """Check if message contains weather query"""
        weather_keywords = ["weather", "temperature", "forecast", "rain", "sunny", 
                          "humidity", "hot", "cold", "temperature", "climate"]
        
        message_lower = message.lower()
        
        if any(keyword in message_lower for keyword in weather_keywords):
            # Extract city name
            import re
            city_patterns = [
                r"weather (?:in|for|at)\s+([a-zA-Z\s]+)",
                r"temperature (?:in|for|at)\s+([a-zA-Z\s]+)",
                r"forecast (?:in|for|at)\s+([a-zA-Z\s]+)",
                r"how's the weather in\s+([a-zA-Z\s]+)",
                r"what's the weather in\s+([a-zA-Z\s]+)"
            ]
            
            for pattern in city_patterns:
                match = re.search(pattern, message_lower)
                if match:
                    city = match.group(1).strip()
                    if city and len(city) > 1:
                        weather_info = await self._get_weather_data(city)
                        if weather_info:
                            return {
                                "response": self._format_weather_response(weather_info),
                                "metadata": {
                                    "has_weather": True,
                                    "city": city,
                                    "temperature": weather_info.get("temperature", 0)
                                }
                            }
        
        return None
    
    async def _get_weather_data(self, city: str) -> Optional[Dict[str, Any]]:
        """Get weather data from OpenWeatherMap API"""
        api_key = os.getenv("OPENWEATHER_API_KEY")
        
        if not api_key or api_key == "your-openweather-api-key":
            return None
        
        try:
            # Get city coordinates
            geo_url = "http://api.openweathermap.org/geo/1.0/direct"
            geo_params = {"q": city, "limit": 1, "appid": api_key}
            
            geo_response = requests.get(geo_url, params=geo_params, timeout=10)
            
            if geo_response.status_code != 200 or not geo_response.json():
                return None
            
            geo_data = geo_response.json()[0]
            lat = geo_data["lat"]
            lon = geo_data["lon"]
            
            # Get weather
            weather_url = "https://api.openweathermap.org/data/2.5/weather"
            weather_params = {
                "lat": lat,
                "lon": lon,
                "appid": api_key,
                "units": "metric"
            }
            
            weather_response = requests.get(weather_url, params=weather_params, timeout=10)
            
            if weather_response.status_code == 200:
                data = weather_response.json()
                return {
                    "city": data.get("name", city),
                    "country": data["sys"].get("country", ""),
                    "temperature": data["main"]["temp"],
                    "feels_like": data["main"]["feels_like"],
                    "humidity": data["main"]["humidity"],
                    "description": data["weather"][0]["description"],
                    "icon": data["weather"][0]["icon"]
                }
        
        except Exception as e:
            logger.error(f"Weather API error: {e}")
        
        return None
    
    def _format_weather_response(self, weather_info: Dict[str, Any]) -> str:
        """Format weather response"""
        emoji_map = {
            "clear": "☀️",
            "clouds": "☁️",
            "rain": "🌧️",
            "drizzle": "🌦️",
            "thunderstorm": "⛈️",
            "snow": "❄️"
        }
        
        description = weather_info["description"].lower()
        emoji = "🌤️"
        for key, value in emoji_map.items():
            if key in description:
                emoji = value
                break
        
        response = f"""
{emoji} **Weather in {weather_info['city']}, {weather_info['country']}**

**Current Conditions:**
• **Temperature:** {weather_info['temperature']:.1f}°C (Feels like {weather_info['feels_like']:.1f}°C)
• **Condition:** {weather_info['description'].title()}
• **Humidity:** {weather_info['humidity']}%

"""
        
        # Add recommendations based on temperature
        temp = weather_info["temperature"]
        if temp > 35:
            response += "\n🔥 **Heat Warning:** Stay hydrated and avoid direct sun exposure."
        elif temp > 25:
            response += "\n☀️ **Warm:** Perfect for outdoor activities!"
        elif temp > 15:
            response += "\n😊 **Pleasant:** Enjoy the comfortable weather."
        elif temp > 5:
            response += "\n🧥 **Cool:** A light jacket is recommended."
        else:
            response += "\n❄️ **Cold:** Bundle up with warm clothing."
        
        return response
    
    def _create_system_prompt(self, topic: str, use_rag: bool, user_message: str) -> str:
        """Create system prompt with context"""
        base_prompts = {
            "general": "You are a helpful, knowledgeable, and friendly AI assistant.",
            "sport": "You are a sports expert with knowledge of various games, players, teams, and tournaments.",
            "science": "You are a scientific expert with knowledge across physics, chemistry, biology, and astronomy.",
            "history": "You are a historian with deep knowledge of world history, civilizations, and historical figures."
        }
        
        system_message = base_prompts.get(topic, base_prompts["general"])
        
        # Add RAG context if available
        if use_rag and self.embedding_manager:
            try:
                context = self.embedding_manager.get_relevant_context(topic, user_message)
                if context:
                    system_message += f"\n\nAdditional context:\n{context}\n\nUse this context when relevant."
            except Exception as e:
                logger.error(f"RAG context error: {e}")
        
        return system_message
    
    def _handle_api_error(self, error: Exception) -> str:
        """Handle API errors gracefully"""
        error_msg = str(error).lower()
        
        if "insufficient_quota" in error_msg:
            return "⚠️ **Service Limit Reached**\n\nOur AI service quota has been exceeded. Please try again later."
        elif "authentication" in error_msg:
            return "🔑 **Authentication Error**\n\nPlease check your API configuration."
        elif "rate limit" in error_msg:
            return "⏱️ **Rate Limit Exceeded**\n\nPlease wait a moment before trying again."
        else:
            return "❌ **Service Temporarily Unavailable**\n\nPlease try again in a few moments."