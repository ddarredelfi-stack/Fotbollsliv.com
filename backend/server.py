from fastapi import FastAPI, APIRouter, Query, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional
import uuid
from datetime import datetime
import httpx
from bs4 import BeautifulSoup
import asyncio
import re

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ.get('DB_NAME', 'fotbollsliv')]

# Create the main app without a prefix
app = FastAPI(title="Fotbollsliv API")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Cache for data
data_cache = {
    "marathon_table": None,
    "top_scorers": None,
    "last_update": None
}

# --- Data Models ---
class TeamEntry(BaseModel):
    rank: int
    display_rank: int
    team_id: str
    team_name: str
    team_short: str
    county: str
    league_group: str
    division: str
    matches_played: int
    wins: int
    draws: int
    losses: int
    goals_for: int
    goals_against: int
    goal_difference: int
    points: int
    weighted_points: float

class PlayerEntry(BaseModel):
    rank: int
    player_name: str
    team_name: str
    division: str
    goals: int
    matches: int
    weighted_goals: float
    multiplier: float

class MarathonTableResponse(BaseModel):
    entries: List[TeamEntry]
    total: int
    page: int
    per_page: int
    total_pages: int
    season: int
    divisions: List[str]

class TopScorersResponse(BaseModel):
    players: List[PlayerEntry]
    total: int
    divisions: List[str]
    season: int
    total_goals: int
    unique_teams: int

class Ad(BaseModel):
    id: str
    title: str
    image_url: str
    link_url: str
    position: str

class AdsResponse(BaseModel):
    ads: List[Ad]

class LoginRequest(BaseModel):
    email: str
    password: str

class RegisterRequest(BaseModel):
    email: str
    password: str
    username: Optional[str] = None

class UserResponse(BaseModel):
    id: str
    email: str
    username: Optional[str] = None

# --- Static Data (Based on fotbollsliv.com 2025 season) ---

# Marathon Table Data - Top 100 teams
MARATHON_TABLE_DATA = [
    {"rank": 1, "team_name": "Mjällby AIF", "team_short": "MJÄ", "division": "Allsvenskan", "county": "Blekinge", "matches_played": 30, "wins": 23, "draws": 6, "losses": 1, "goals_for": 57, "goals_against": 18, "goal_difference": 39, "points": 75, "weighted_points": 225.0},
    {"rank": 2, "team_name": "Hammarby IF", "team_short": "HAM", "division": "Allsvenskan", "county": "Stockholm", "matches_played": 30, "wins": 19, "draws": 5, "losses": 6, "goals_for": 60, "goals_against": 29, "goal_difference": 31, "points": 62, "weighted_points": 186.0},
    {"rank": 3, "team_name": "Västerås SK", "team_short": "VÄS", "division": "Superettan", "county": "Västmanland", "matches_played": 30, "wins": 20, "draws": 5, "losses": 5, "goals_for": 62, "goals_against": 30, "goal_difference": 32, "points": 65, "weighted_points": 162.5},
    {"rank": 4, "team_name": "Kalmar FF", "team_short": "KAL", "division": "Superettan", "county": "Kalmar", "matches_played": 30, "wins": 18, "draws": 10, "losses": 2, "goals_for": 52, "goals_against": 21, "goal_difference": 31, "points": 64, "weighted_points": 160.0},
    {"rank": 5, "team_name": "GAIS", "team_short": "GAI", "division": "Allsvenskan", "county": "Västra Götaland", "matches_played": 30, "wins": 14, "draws": 10, "losses": 6, "goals_for": 45, "goals_against": 30, "goal_difference": 15, "points": 52, "weighted_points": 156.0},
    {"rank": 6, "team_name": "IFK Göteborg", "team_short": "IFG", "division": "Allsvenskan", "county": "Västra Götaland", "matches_played": 30, "wins": 16, "draws": 3, "losses": 11, "goals_for": 41, "goals_against": 33, "goal_difference": 8, "points": 51, "weighted_points": 153.0},
    {"rank": 7, "team_name": "Djurgårdens IF", "team_short": "DJU", "division": "Allsvenskan", "county": "Stockholm", "matches_played": 30, "wins": 13, "draws": 10, "losses": 7, "goals_for": 52, "goals_against": 32, "goal_difference": 20, "points": 49, "weighted_points": 147.0},
    {"rank": 8, "team_name": "Malmö FF", "team_short": "MAL", "division": "Allsvenskan", "county": "Skåne", "matches_played": 30, "wins": 13, "draws": 10, "losses": 7, "goals_for": 46, "goals_against": 33, "goal_difference": 13, "points": 49, "weighted_points": 147.0},
    {"rank": 9, "team_name": "AIK", "team_short": "AIK", "division": "Allsvenskan", "county": "Stockholm", "matches_played": 30, "wins": 13, "draws": 9, "losses": 8, "goals_for": 40, "goals_against": 33, "goal_difference": 7, "points": 48, "weighted_points": 144.0},
    {"rank": 10, "team_name": "Örgryte IS", "team_short": "ÖRG", "division": "Superettan", "county": "Västra Götaland", "matches_played": 30, "wins": 16, "draws": 8, "losses": 6, "goals_for": 57, "goals_against": 33, "goal_difference": 24, "points": 56, "weighted_points": 140.0},
    {"rank": 11, "team_name": "Ljungskile SK", "team_short": "LJU", "division": "Division 1", "county": "Västra Götaland", "matches_played": 30, "wins": 21, "draws": 3, "losses": 6, "goals_for": 82, "goals_against": 31, "goal_difference": 51, "points": 66, "weighted_points": 132.0},
    {"rank": 12, "team_name": "Nordic United FC", "team_short": "NUF", "division": "Division 1", "county": "Stockholm", "matches_played": 30, "wins": 20, "draws": 5, "losses": 5, "goals_for": 67, "goals_against": 33, "goal_difference": 34, "points": 65, "weighted_points": 130.0},
    {"rank": 13, "team_name": "Hammarby TFF", "team_short": "HTF", "division": "Division 1", "county": "Stockholm", "matches_played": 30, "wins": 19, "draws": 7, "losses": 4, "goals_for": 62, "goals_against": 31, "goal_difference": 31, "points": 64, "weighted_points": 128.0},
    {"rank": 14, "team_name": "Norrby IF", "team_short": "NOR", "division": "Division 1", "county": "Västra Götaland", "matches_played": 30, "wins": 19, "draws": 6, "losses": 5, "goals_for": 65, "goals_against": 30, "goal_difference": 35, "points": 63, "weighted_points": 126.0},
    {"rank": 15, "team_name": "Jönköpings Södra IF", "team_short": "JSI", "division": "Division 1", "county": "Jönköping", "matches_played": 30, "wins": 19, "draws": 5, "losses": 6, "goals_for": 41, "goals_against": 22, "goal_difference": 19, "points": 62, "weighted_points": 124.0},
    {"rank": 16, "team_name": "IK Oddevold", "team_short": "ODD", "division": "Superettan", "county": "Västra Götaland", "matches_played": 30, "wins": 13, "draws": 9, "losses": 8, "goals_for": 42, "goals_against": 36, "goal_difference": 6, "points": 48, "weighted_points": 120.0},
    {"rank": 17, "team_name": "IF Elfsborg", "team_short": "ELF", "division": "Allsvenskan", "county": "Västra Götaland", "matches_played": 30, "wins": 12, "draws": 4, "losses": 14, "goals_for": 45, "goals_against": 51, "goal_difference": -6, "points": 40, "weighted_points": 120.0},
    {"rank": 18, "team_name": "IK Sirius", "team_short": "SIR", "division": "Allsvenskan", "county": "Uppsala", "matches_played": 30, "wins": 11, "draws": 6, "losses": 13, "goals_for": 53, "goals_against": 51, "goal_difference": 2, "points": 39, "weighted_points": 117.0},
    {"rank": 19, "team_name": "Falkenbergs FF", "team_short": "FAL", "division": "Superettan", "county": "Halland", "matches_played": 30, "wins": 12, "draws": 10, "losses": 8, "goals_for": 53, "goals_against": 36, "goal_difference": 17, "points": 46, "weighted_points": 115.0},
    {"rank": 20, "team_name": "Hässleholms IF", "team_short": "HÄS", "division": "Division 1", "county": "Skåne", "matches_played": 30, "wins": 18, "draws": 3, "losses": 9, "goals_for": 49, "goals_against": 31, "goal_difference": 18, "points": 57, "weighted_points": 114.0},
    {"rank": 21, "team_name": "Vasalunds IF", "team_short": "VAS", "division": "Division 1", "county": "Stockholm", "matches_played": 30, "wins": 17, "draws": 5, "losses": 8, "goals_for": 73, "goals_against": 41, "goal_difference": 32, "points": 56, "weighted_points": 112.0},
    {"rank": 22, "team_name": "Stockholm Internazionale", "team_short": "STI", "division": "Division 1", "county": "Stockholm", "matches_played": 30, "wins": 16, "draws": 8, "losses": 6, "goals_for": 53, "goals_against": 23, "goal_difference": 30, "points": 56, "weighted_points": 112.0},
    {"rank": 23, "team_name": "IF Karlstad", "team_short": "KAR", "division": "Division 1", "county": "Värmland", "matches_played": 30, "wins": 16, "draws": 6, "losses": 8, "goals_for": 64, "goals_against": 40, "goal_difference": 24, "points": 54, "weighted_points": 108.0},
    {"rank": 24, "team_name": "Varbergs BoIS", "team_short": "VAR", "division": "Superettan", "county": "Halland", "matches_played": 30, "wins": 11, "draws": 10, "losses": 9, "goals_for": 45, "goals_against": 42, "goal_difference": 3, "points": 43, "weighted_points": 107.5},
    {"rank": 25, "team_name": "BK Häcken", "team_short": "HÄC", "division": "Allsvenskan", "county": "Västra Götaland", "matches_played": 30, "wins": 9, "draws": 8, "losses": 13, "goals_for": 42, "goals_against": 50, "goal_difference": -8, "points": 35, "weighted_points": 105.0},
    {"rank": 26, "team_name": "Halmstads BK", "team_short": "HAL", "division": "Allsvenskan", "county": "Halland", "matches_played": 30, "wins": 10, "draws": 5, "losses": 15, "goals_for": 24, "goals_against": 50, "goal_difference": -26, "points": 35, "weighted_points": 105.0},
    {"rank": 27, "team_name": "Helsingborgs IF", "team_short": "HEL", "division": "Superettan", "county": "Skåne", "matches_played": 30, "wins": 11, "draws": 8, "losses": 11, "goals_for": 42, "goals_against": 39, "goal_difference": 3, "points": 41, "weighted_points": 102.5},
    {"rank": 28, "team_name": "IK Brage", "team_short": "BRA", "division": "Superettan", "county": "Dalarna", "matches_played": 30, "wins": 11, "draws": 8, "losses": 11, "goals_for": 51, "goals_against": 51, "goal_difference": 0, "points": 41, "weighted_points": 102.5},
    {"rank": 29, "team_name": "Landskrona BoIS", "team_short": "LAN", "division": "Superettan", "county": "Skåne", "matches_played": 30, "wins": 11, "draws": 8, "losses": 11, "goals_for": 39, "goals_against": 47, "goal_difference": -8, "points": 41, "weighted_points": 102.5},
    {"rank": 30, "team_name": "Sandvikens IF", "team_short": "SAN", "division": "Superettan", "county": "Gävleborg", "matches_played": 30, "wins": 12, "draws": 5, "losses": 13, "goals_for": 36, "goals_against": 47, "goal_difference": -11, "points": 41, "weighted_points": 102.5},
    {"rank": 31, "team_name": "Atvidabergs FF", "team_short": "ATV", "division": "Division 2", "county": "Östergötland", "matches_played": 26, "wins": 20, "draws": 3, "losses": 3, "goals_for": 62, "goals_against": 23, "goal_difference": 39, "points": 63, "weighted_points": 100.8},
    {"rank": 32, "team_name": "GIF Sundsvall", "team_short": "GIF", "division": "Superettan", "county": "Västernorrland", "matches_played": 30, "wins": 11, "draws": 7, "losses": 12, "goals_for": 36, "goals_against": 38, "goal_difference": -2, "points": 40, "weighted_points": 100.0},
    {"rank": 33, "team_name": "Järfälla IF", "team_short": "JÄR", "division": "Division 2", "county": "Stockholm", "matches_played": 26, "wins": 19, "draws": 4, "losses": 3, "goals_for": 60, "goals_against": 19, "goal_difference": 41, "points": 61, "weighted_points": 97.6},
    {"rank": 34, "team_name": "Laholms FK", "team_short": "LAH", "division": "Division 2", "county": "Halland", "matches_played": 26, "wins": 19, "draws": 3, "losses": 4, "goals_for": 69, "goals_against": 33, "goal_difference": 36, "points": 60, "weighted_points": 96.0},
    {"rank": 35, "team_name": "IF Brommapojkarna", "team_short": "BRO", "division": "Allsvenskan", "county": "Stockholm", "matches_played": 30, "wins": 9, "draws": 4, "losses": 17, "goals_for": 40, "goals_against": 47, "goal_difference": -7, "points": 31, "weighted_points": 93.0},
    {"rank": 36, "team_name": "Kristianstads FF", "team_short": "KRI", "division": "Division 2", "county": "Skåne", "matches_played": 26, "wins": 18, "draws": 4, "losses": 4, "goals_for": 47, "goals_against": 22, "goal_difference": 25, "points": 58, "weighted_points": 92.8},
    {"rank": 37, "team_name": "Östersunds FK", "team_short": "ÖST", "division": "Superettan", "county": "Jämtland", "matches_played": 30, "wins": 9, "draws": 9, "losses": 12, "goals_for": 33, "goals_against": 51, "goal_difference": -18, "points": 36, "weighted_points": 90.0},
    {"rank": 38, "team_name": "Degerfors IF", "team_short": "DEG", "division": "Allsvenskan", "county": "Örebro", "matches_played": 30, "wins": 8, "draws": 6, "losses": 16, "goals_for": 33, "goals_against": 52, "goal_difference": -19, "points": 30, "weighted_points": 90.0},
    {"rank": 39, "team_name": "Tvååkers IF", "team_short": "TVÅ", "division": "Division 2", "county": "Halland", "matches_played": 26, "wins": 17, "draws": 5, "losses": 4, "goals_for": 70, "goals_against": 25, "goal_difference": 45, "points": 56, "weighted_points": 89.6},
    {"rank": 40, "team_name": "Falu BS", "team_short": "FAB", "division": "Division 2", "county": "Dalarna", "matches_played": 26, "wins": 16, "draws": 7, "losses": 3, "goals_for": 53, "goals_against": 24, "goal_difference": 29, "points": 55, "weighted_points": 88.0},
    {"rank": 41, "team_name": "IFK Norrköping", "team_short": "NOR", "division": "Allsvenskan", "county": "Östergötland", "matches_played": 30, "wins": 8, "draws": 5, "losses": 17, "goals_for": 40, "goals_against": 57, "goal_difference": -17, "points": 29, "weighted_points": 87.0},
    {"rank": 42, "team_name": "FK Karlskrona", "team_short": "FKK", "division": "Division 2", "county": "Blekinge", "matches_played": 26, "wins": 16, "draws": 5, "losses": 5, "goals_for": 59, "goals_against": 28, "goal_difference": 31, "points": 53, "weighted_points": 84.8},
    {"rank": 43, "team_name": "Assyriska FF", "team_short": "ASS", "division": "Division 1", "county": "Stockholm", "matches_played": 30, "wins": 12, "draws": 6, "losses": 12, "goals_for": 43, "goals_against": 41, "goal_difference": 2, "points": 42, "weighted_points": 84.0},
    {"rank": 44, "team_name": "Lunds BK", "team_short": "LUN", "division": "Division 1", "county": "Skåne", "matches_played": 30, "wins": 12, "draws": 6, "losses": 12, "goals_for": 43, "goals_against": 41, "goal_difference": 2, "points": 42, "weighted_points": 84.0},
    {"rank": 45, "team_name": "FC Arlanda", "team_short": "FCA", "division": "Division 1", "county": "Stockholm", "matches_played": 30, "wins": 12, "draws": 6, "losses": 12, "goals_for": 48, "goals_against": 48, "goal_difference": 0, "points": 42, "weighted_points": 84.0},
    {"rank": 46, "team_name": "FBK Karlstad", "team_short": "FBK", "division": "Division 2", "county": "Värmland", "matches_played": 26, "wins": 16, "draws": 4, "losses": 6, "goals_for": 62, "goals_against": 29, "goal_difference": 33, "points": 52, "weighted_points": 83.2},
    {"rank": 47, "team_name": "AFC Eskilstuna", "team_short": "AFC", "division": "Division 1", "county": "Södermanland", "matches_played": 30, "wins": 12, "draws": 5, "losses": 13, "goals_for": 53, "goals_against": 65, "goal_difference": -12, "points": 41, "weighted_points": 82.0},
    {"rank": 48, "team_name": "Rågsveds IF", "team_short": "RÅG", "division": "Division 2", "county": "Stockholm", "matches_played": 26, "wins": 16, "draws": 3, "losses": 7, "goals_for": 63, "goals_against": 29, "goal_difference": 34, "points": 51, "weighted_points": 81.6},
    {"rank": 49, "team_name": "Motala AIF", "team_short": "MOT", "division": "Division 2", "county": "Östergötland", "matches_played": 26, "wins": 15, "draws": 6, "losses": 5, "goals_for": 58, "goals_against": 35, "goal_difference": 23, "points": 51, "weighted_points": 81.6},
    {"rank": 50, "team_name": "Ariana FC", "team_short": "ARI", "division": "Division 1", "county": "Stockholm", "matches_played": 30, "wins": 10, "draws": 9, "losses": 11, "goals_for": 43, "goals_against": 41, "goal_difference": 2, "points": 39, "weighted_points": 78.0},
]

# Top Scorers Data
TOP_SCORERS_DATA = [
    {"rank": 1, "player_name": "August Priske Flyger", "team_name": "Djurgårdens IF", "division": "Allsvenskan", "goals": 18, "matches": 27, "weighted_goals": 54.0, "multiplier": 3.0},
    {"rank": 2, "player_name": "Ibrahim Yalatif Diabate", "team_name": "GAIS", "division": "Allsvenskan", "goals": 18, "matches": 29, "weighted_goals": 54.0, "multiplier": 3.0},
    {"rank": 3, "player_name": "Amar Muhsin", "team_name": "IK Brage", "division": "Superettan", "goals": 21, "matches": 29, "weighted_goals": 52.5, "multiplier": 2.5},
    {"rank": 4, "player_name": "Nahir Besara", "team_name": "Hammarby IF", "division": "Allsvenskan", "goals": 17, "matches": 30, "weighted_goals": 51.0, "multiplier": 3.0},
    {"rank": 5, "player_name": "Leo Walta", "team_name": "IK Sirius", "division": "Allsvenskan", "goals": 16, "matches": 30, "weighted_goals": 48.0, "multiplier": 3.0},
    {"rank": 6, "player_name": "Noah Christoffersson", "team_name": "Örgryte IS", "division": "Superettan", "goals": 18, "matches": 29, "weighted_goals": 45.0, "multiplier": 2.5},
    {"rank": 7, "player_name": "Alfons Nygaard", "team_name": "Onsala BK", "division": "Division 2", "goals": 28, "matches": 26, "weighted_goals": 42.0, "multiplier": 1.5},
    {"rank": 8, "player_name": "Vilmer Tyrén", "team_name": "Ljungskile SK", "division": "Division 1", "goals": 20, "matches": 27, "weighted_goals": 40.0, "multiplier": 2.0},
    {"rank": 9, "player_name": "Granit Hana", "team_name": "Motala AIF", "division": "Division 2", "goals": 26, "matches": 26, "weighted_goals": 39.0, "multiplier": 1.5},
    {"rank": 10, "player_name": "Kamil Dawid Dudziak", "team_name": "Karlbergs BK", "division": "Division 1", "goals": 19, "matches": 30, "weighted_goals": 38.0, "multiplier": 2.0},
    {"rank": 11, "player_name": "Linus Zetterström", "team_name": "Enköpings SK", "division": "Division 1", "goals": 19, "matches": 27, "weighted_goals": 38.0, "multiplier": 2.0},
    {"rank": 12, "player_name": "Eythor Martin Björgolfsson", "team_name": "Umeå FC", "division": "Superettan", "goals": 15, "matches": 29, "weighted_goals": 37.5, "multiplier": 2.5},
    {"rank": 13, "player_name": "Max Fenger", "team_name": "IFK Göteborg", "division": "Allsvenskan", "goals": 12, "matches": 30, "weighted_goals": 36.0, "multiplier": 3.0},
    {"rank": 14, "player_name": "William Videhult", "team_name": "Sollentuna FK", "division": "Division 1", "goals": 18, "matches": 29, "weighted_goals": 36.0, "multiplier": 2.0},
    {"rank": 15, "player_name": "Ishak Shamoun", "team_name": "Västra Frölunda IF", "division": "Division 2", "goals": 24, "matches": 25, "weighted_goals": 36.0, "multiplier": 1.5},
    {"rank": 16, "player_name": "David Johannesson", "team_name": "Säffle SK", "division": "Division 3", "goals": 29, "matches": 22, "weighted_goals": 34.8, "multiplier": 1.2},
    {"rank": 17, "player_name": "Lukas Sunesson", "team_name": "Stockholm Internazionale", "division": "Division 1", "goals": 17, "matches": 29, "weighted_goals": 34.0, "multiplier": 2.0},
    {"rank": 18, "player_name": "Pa Amat Dibba", "team_name": "IFK Haninge", "division": "Division 1", "goals": 17, "matches": 29, "weighted_goals": 34.0, "multiplier": 2.0},
    {"rank": 19, "player_name": "Linus Lyck", "team_name": "Jönköpings Södra IF", "division": "Division 1", "goals": 17, "matches": 30, "weighted_goals": 34.0, "multiplier": 2.0},
    {"rank": 20, "player_name": "Christoffer Nyman", "team_name": "IFK Norrköping", "division": "Allsvenskan", "goals": 11, "matches": 27, "weighted_goals": 33.0, "multiplier": 3.0},
    {"rank": 21, "player_name": "Robbie Ure", "team_name": "IK Sirius", "division": "Allsvenskan", "goals": 11, "matches": 30, "weighted_goals": 33.0, "multiplier": 3.0},
    {"rank": 22, "player_name": "Adam Jemal", "team_name": "Rågsveds IF", "division": "Division 2", "goals": 22, "matches": 25, "weighted_goals": 33.0, "multiplier": 1.5},
    {"rank": 23, "player_name": "Martin Andersson", "team_name": "FK Karlskrona", "division": "Division 2", "goals": 22, "matches": 21, "weighted_goals": 33.0, "multiplier": 1.5},
    {"rank": 24, "player_name": "Albin Andersson", "team_name": "Falkenbergs FF", "division": "Superettan", "goals": 13, "matches": 29, "weighted_goals": 32.5, "multiplier": 2.5},
    {"rank": 25, "player_name": "Rasmus Wiedesheim-Paul", "team_name": "IK Oddevold", "division": "Superettan", "goals": 13, "matches": 30, "weighted_goals": 32.5, "multiplier": 2.5},
    {"rank": 26, "player_name": "Adam Johansson", "team_name": "Bollstanäs SK", "division": "Division 2", "goals": 21, "matches": 26, "weighted_goals": 31.5, "multiplier": 1.5},
    {"rank": 27, "player_name": "Ekin Bulut", "team_name": "Täby FK", "division": "Division 2", "goals": 21, "matches": 25, "weighted_goals": 31.5, "multiplier": 1.5},
    {"rank": 28, "player_name": "Ännäss Al Hamlawi", "team_name": "Laholms FK", "division": "Division 2", "goals": 21, "matches": 25, "weighted_goals": 31.5, "multiplier": 1.5},
    {"rank": 29, "player_name": "Elliot Stroud", "team_name": "Mjällby AIF", "division": "Allsvenskan", "goals": 10, "matches": 28, "weighted_goals": 30.0, "multiplier": 3.0},
    {"rank": 30, "player_name": "Victor Stange Lind", "team_name": "IF Brommapojkarna", "division": "Allsvenskan", "goals": 10, "matches": 27, "weighted_goals": 30.0, "multiplier": 3.0},
    {"rank": 31, "player_name": "Alexander Johansson", "team_name": "Helsingborgs IF", "division": "Superettan", "goals": 12, "matches": 28, "weighted_goals": 30.0, "multiplier": 2.5},
    {"rank": 32, "player_name": "Karl Holmberg", "team_name": "Örebro SK", "division": "Superettan", "goals": 12, "matches": 29, "weighted_goals": 30.0, "multiplier": 2.5},
    {"rank": 33, "player_name": "Wilhelm Loeper", "team_name": "Helsingborgs IF", "division": "Superettan", "goals": 12, "matches": 30, "weighted_goals": 30.0, "multiplier": 2.5},
    {"rank": 34, "player_name": "Elias Alarcon Mac Callum", "team_name": "FoC Farsta FF", "division": "Division 2", "goals": 20, "matches": 25, "weighted_goals": 30.0, "multiplier": 1.5},
    {"rank": 35, "player_name": "Laban Ehrendahl", "team_name": "Lindö FF", "division": "Division 3", "goals": 25, "matches": 22, "weighted_goals": 30.0, "multiplier": 1.2},
    {"rank": 36, "player_name": "Niklas Bengtsson", "team_name": "Forshaga IF", "division": "Division 3", "goals": 24, "matches": 21, "weighted_goals": 28.8, "multiplier": 1.2},
    {"rank": 37, "player_name": "Eliyo Türkan", "team_name": "BK Forward", "division": "Division 2", "goals": 19, "matches": 25, "weighted_goals": 28.5, "multiplier": 1.5},
    {"rank": 38, "player_name": "Odera Samuel Onuchukwu", "team_name": "Hammarby TFF", "division": "Division 1", "goals": 14, "matches": 30, "weighted_goals": 28.0, "multiplier": 2.0},
    {"rank": 39, "player_name": "Shergo Shhab", "team_name": "Nordic United FC", "division": "Division 1", "goals": 14, "matches": 15, "weighted_goals": 28.0, "multiplier": 2.0},
    {"rank": 40, "player_name": "Gabriel Johnson", "team_name": "Hässleholms IF", "division": "Division 1", "goals": 14, "matches": 28, "weighted_goals": 28.0, "multiplier": 2.0},
    {"rank": 41, "player_name": "Emil Fritzell", "team_name": "IFK Eskilstuna", "division": "Division 3", "goals": 23, "matches": 21, "weighted_goals": 27.6, "multiplier": 1.2},
    {"rank": 42, "player_name": "Tokmac Nguen", "team_name": "Djurgårdens IF", "division": "Allsvenskan", "goals": 9, "matches": 29, "weighted_goals": 27.0, "multiplier": 3.0},
    {"rank": 43, "player_name": "Alexander Sjöström", "team_name": "IFK Hässleholm", "division": "Division 2", "goals": 18, "matches": 26, "weighted_goals": 27.0, "multiplier": 1.5},
    {"rank": 44, "player_name": "Hugo Borstam", "team_name": "Sölvesborgs GIF", "division": "Division 2", "goals": 18, "matches": 25, "weighted_goals": 27.0, "multiplier": 1.5},
    {"rank": 45, "player_name": "Karl Landsten", "team_name": "Lindome GIF", "division": "Division 2", "goals": 18, "matches": 18, "weighted_goals": 27.0, "multiplier": 1.5},
    {"rank": 46, "player_name": "Oskar Nordlund", "team_name": "Fränsta IK", "division": "Division 3", "goals": 22, "matches": 20, "weighted_goals": 26.4, "multiplier": 1.2},
    {"rank": 47, "player_name": "Kenan Cehajic", "team_name": "IF Karlstad Fotbollutveckling", "division": "Division 3", "goals": 22, "matches": 21, "weighted_goals": 26.4, "multiplier": 1.2},
    {"rank": 48, "player_name": "Ibrahim Adewale", "team_name": "IF Karlstad", "division": "Division 1", "goals": 13, "matches": 29, "weighted_goals": 26.0, "multiplier": 2.0},
    {"rank": 49, "player_name": "Jerome Tibbling Ugwo", "team_name": "Assyriska FF", "division": "Division 1", "goals": 13, "matches": 29, "weighted_goals": 26.0, "multiplier": 2.0},
    {"rank": 50, "player_name": "Tim Amilon Persson", "team_name": "Ängelholms FF", "division": "Division 1", "goals": 13, "matches": 26, "weighted_goals": 26.0, "multiplier": 2.0},
]

# Ads data
ADS_DATA = [
    {"id": "1", "title": "Vampli - Vår sponsor", "image_url": "https://cdn.builder.io/api/v1/image/assets/3da89019870a49229571fcc94bc93265/1c13808b0453c94b9ecc322faae3fa222ec45ec6", "link_url": "https://vampli.com/", "position": "top"},
]

DIVISIONS = ["Allsvenskan", "Superettan", "Division 1", "Division 2", "Division 3"]

# --- API Endpoints ---

@api_router.get("/")
async def root():
    return {"message": "Fotbollsliv API", "version": "1.0.0"}

@api_router.get("/marathon-table", response_model=MarathonTableResponse)
async def get_marathon_table(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=100),
    division: Optional[str] = None,
    season: int = Query(2025)
):
    """Get the marathon table with team rankings"""
    
    # Filter by division if specified
    filtered_data = MARATHON_TABLE_DATA.copy()
    if division:
        filtered_data = [t for t in filtered_data if t["division"] == division]
    
    # Calculate pagination
    total = len(filtered_data)
    total_pages = (total + per_page - 1) // per_page
    start = (page - 1) * per_page
    end = start + per_page
    
    # Get page data
    page_data = filtered_data[start:end]
    
    # Convert to TeamEntry objects
    entries = []
    for idx, team in enumerate(page_data):
        entries.append(TeamEntry(
            rank=team["rank"],
            display_rank=team["rank"],
            team_id=str(team["rank"]),
            team_name=team["team_name"],
            team_short=team["team_short"],
            county=team["county"],
            league_group=team["division"],
            division=team["division"],
            matches_played=team["matches_played"],
            wins=team["wins"],
            draws=team["draws"],
            losses=team["losses"],
            goals_for=team["goals_for"],
            goals_against=team["goals_against"],
            goal_difference=team["goal_difference"],
            points=team["points"],
            weighted_points=team["weighted_points"]
        ))
    
    return MarathonTableResponse(
        entries=entries,
        total=total,
        page=page,
        per_page=per_page,
        total_pages=total_pages,
        season=season,
        divisions=DIVISIONS
    )

@api_router.get("/top-scorers", response_model=TopScorersResponse)
async def get_top_scorers(
    division: Optional[str] = None,
    season: int = Query(2025)
):
    """Get the top scorers list"""
    
    # Filter by division if specified
    filtered_data = TOP_SCORERS_DATA.copy()
    if division:
        filtered_data = [p for p in filtered_data if p["division"] == division]
    
    # Convert to PlayerEntry objects
    players = []
    for idx, player in enumerate(filtered_data):
        players.append(PlayerEntry(
            rank=idx + 1 if division else player["rank"],
            player_name=player["player_name"],
            team_name=player["team_name"],
            division=player["division"],
            goals=player["goals"],
            matches=player["matches"],
            weighted_goals=player["weighted_goals"],
            multiplier=player["multiplier"]
        ))
    
    # Calculate totals
    total_goals = sum(p["goals"] for p in filtered_data)
    unique_teams = len(set(p["team_name"] for p in filtered_data))
    
    return TopScorersResponse(
        players=players,
        total=len(players),
        divisions=DIVISIONS,
        season=season,
        total_goals=total_goals,
        unique_teams=unique_teams
    )

@api_router.get("/ads", response_model=AdsResponse)
async def get_ads():
    """Get advertisements"""
    ads = [Ad(**ad) for ad in ADS_DATA]
    return AdsResponse(ads=ads)

@api_router.post("/auth/login")
async def login(request: LoginRequest):
    """User login"""
    # Simple mock authentication
    user = await db.users.find_one({"email": request.email})
    if not user:
        raise HTTPException(status_code=401, detail="Felaktig e-post eller lösenord")
    
    # In production, verify password hash
    if user.get("password") != request.password:
        raise HTTPException(status_code=401, detail="Felaktig e-post eller lösenord")
    
    return {
        "message": "Inloggning lyckades",
        "user": UserResponse(
            id=str(user["_id"]),
            email=user["email"],
            username=user.get("username")
        )
    }

@api_router.post("/auth/register")
async def register(request: RegisterRequest):
    """User registration"""
    # Check if user exists
    existing = await db.users.find_one({"email": request.email})
    if existing:
        raise HTTPException(status_code=400, detail="E-postadressen är redan registrerad")
    
    # Create user
    user_doc = {
        "email": request.email,
        "password": request.password,  # In production, hash this!
        "username": request.username,
        "created_at": datetime.utcnow()
    }
    result = await db.users.insert_one(user_doc)
    
    return {
        "message": "Registrering lyckades",
        "user": UserResponse(
            id=str(result.inserted_id),
            email=request.email,
            username=request.username
        )
    }

@api_router.get("/divisions")
async def get_divisions():
    """Get list of all divisions"""
    return {"divisions": DIVISIONS}

@api_router.get("/seasons")
async def get_seasons():
    """Get list of available seasons"""
    return {"seasons": [2025, 2024, 2023, 2022, 2021, 2020]}

@api_router.get("/stats")
async def get_stats():
    """Get overall statistics"""
    return {
        "total_teams": 400,
        "total_players": 395,
        "total_goals": 4389,
        "total_matches": 4798,
        "divisions": 5,
        "unique_teams": 226
    }

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
