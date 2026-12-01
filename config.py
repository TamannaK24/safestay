import os
from dotenv import load_dotenv

#load api keys
load_dotenv()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
SOCRATA_APP_TOKEN = os.getenv("SOCRATA_APP_TOKEN")
SERPAPI_API_KEY = os.getenv("SERPAPI_API_KEY")

#llm configuration
LLM_MODEL = "baidu/ernie-5.5-flash-preview:free"
LLM_URL = "https://openrouter.ai/api/v1/chat/completions"
GEMINI_MODEL = "gemini-3.8-flash"
OLLAMA_MODEL = "llama3.2:3b"
OLLAMA_URL = "http://localhost:11434/api/chat"

XOTELO_LIST_URL = "https://data.xotelo.com/api/list"
XOTELO_RATES_URL = "https://data.xotelo.com/api/rates"

#group information
GROUP_NUMBER = 4
CITY = "Chicago"

#chicago incident data
INCIDENT_URL = "https://data.cityofchicago.org/resource/ijzp-q8t2.json"
NEIGHBORHOOD_FIELD = "community_area"

#chicago community area boundaries
BOUNDARIES_URL = "https://data.cityofchicago.org/resource/igwz-8jzy.geojson"

#hotel api
HOTEL_LOCATION = "g35805"

#incident date range
START_DATE = "2022-01-01"
END_DATE = "2025-01-01"

#openstreetmap api
OVERPASS_URL = "https://overpass-api.de/api/interpreter"