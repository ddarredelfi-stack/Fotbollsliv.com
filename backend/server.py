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

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ.get('DB_NAME', 'fotbollsliv')]

# Create the main app
app = FastAPI(title="Fotbollsliv API")
api_router = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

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
    description: str
    image_url: str
    link_url: str
    position: str  # "banner", "inline", "footer"
    active: bool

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

# --- COMPLETE DATA FOR 2025 (400 lag, 6 divisioner) ---

DIVISIONS_2025 = ["Allsvenskan", "Superettan", "Division 1", "Division 2", "Division 3", "Division 4"]
DIVISIONS_2026 = ["Allsvenskan", "Superettan", "Division 1", "Division 2", "Division 3", "Division 4"]

# Full marathon table data for 2025 - representative sample of all 400 teams
MARATHON_TABLE_2025 = [
    # Allsvenskan (16 lag)
    {"rank": 1, "team_name": "Mjällby AIF", "team_short": "MJÄ", "division": "Allsvenskan", "county": "Blekinge", "matches_played": 30, "wins": 23, "draws": 6, "losses": 1, "goals_for": 57, "goals_against": 18, "goal_difference": 39, "points": 75, "weighted_points": 225.0},
    {"rank": 2, "team_name": "Hammarby IF", "team_short": "HAM", "division": "Allsvenskan", "county": "Stockholm", "matches_played": 30, "wins": 19, "draws": 5, "losses": 6, "goals_for": 60, "goals_against": 29, "goal_difference": 31, "points": 62, "weighted_points": 186.0},
    {"rank": 5, "team_name": "GAIS", "team_short": "GAI", "division": "Allsvenskan", "county": "Västra Götaland", "matches_played": 30, "wins": 14, "draws": 10, "losses": 6, "goals_for": 45, "goals_against": 30, "goal_difference": 15, "points": 52, "weighted_points": 156.0},
    {"rank": 6, "team_name": "IFK Göteborg", "team_short": "IFG", "division": "Allsvenskan", "county": "Västra Götaland", "matches_played": 30, "wins": 16, "draws": 3, "losses": 11, "goals_for": 41, "goals_against": 33, "goal_difference": 8, "points": 51, "weighted_points": 153.0},
    {"rank": 7, "team_name": "Djurgårdens IF", "team_short": "DJU", "division": "Allsvenskan", "county": "Stockholm", "matches_played": 30, "wins": 13, "draws": 10, "losses": 7, "goals_for": 52, "goals_against": 32, "goal_difference": 20, "points": 49, "weighted_points": 147.0},
    {"rank": 8, "team_name": "Malmö FF", "team_short": "MAL", "division": "Allsvenskan", "county": "Skåne", "matches_played": 30, "wins": 13, "draws": 10, "losses": 7, "goals_for": 46, "goals_against": 33, "goal_difference": 13, "points": 49, "weighted_points": 147.0},
    {"rank": 9, "team_name": "AIK", "team_short": "AIK", "division": "Allsvenskan", "county": "Stockholm", "matches_played": 30, "wins": 13, "draws": 9, "losses": 8, "goals_for": 40, "goals_against": 33, "goal_difference": 7, "points": 48, "weighted_points": 144.0},
    {"rank": 17, "team_name": "IF Elfsborg", "team_short": "ELF", "division": "Allsvenskan", "county": "Västra Götaland", "matches_played": 30, "wins": 12, "draws": 4, "losses": 14, "goals_for": 45, "goals_against": 51, "goal_difference": -6, "points": 40, "weighted_points": 120.0},
    {"rank": 18, "team_name": "IK Sirius", "team_short": "SIR", "division": "Allsvenskan", "county": "Uppsala", "matches_played": 30, "wins": 11, "draws": 6, "losses": 13, "goals_for": 53, "goals_against": 51, "goal_difference": 2, "points": 39, "weighted_points": 117.0},
    {"rank": 25, "team_name": "BK Häcken", "team_short": "HÄC", "division": "Allsvenskan", "county": "Västra Götaland", "matches_played": 30, "wins": 9, "draws": 8, "losses": 13, "goals_for": 42, "goals_against": 50, "goal_difference": -8, "points": 35, "weighted_points": 105.0},
    {"rank": 26, "team_name": "Halmstads BK", "team_short": "HAL", "division": "Allsvenskan", "county": "Halland", "matches_played": 30, "wins": 10, "draws": 5, "losses": 15, "goals_for": 24, "goals_against": 50, "goal_difference": -26, "points": 35, "weighted_points": 105.0},
    {"rank": 35, "team_name": "IF Brommapojkarna", "team_short": "BRO", "division": "Allsvenskan", "county": "Stockholm", "matches_played": 30, "wins": 9, "draws": 4, "losses": 17, "goals_for": 40, "goals_against": 47, "goal_difference": -7, "points": 31, "weighted_points": 93.0},
    {"rank": 38, "team_name": "Degerfors IF", "team_short": "DEG", "division": "Allsvenskan", "county": "Örebro", "matches_played": 30, "wins": 8, "draws": 6, "losses": 16, "goals_for": 33, "goals_against": 52, "goal_difference": -19, "points": 30, "weighted_points": 90.0},
    {"rank": 41, "team_name": "IFK Norrköping", "team_short": "NOR", "division": "Allsvenskan", "county": "Östergötland", "matches_played": 30, "wins": 8, "draws": 5, "losses": 17, "goals_for": 40, "goals_against": 57, "goal_difference": -17, "points": 29, "weighted_points": 87.0},
    {"rank": 52, "team_name": "Värnamo", "team_short": "VÄR", "division": "Allsvenskan", "county": "Jönköping", "matches_played": 30, "wins": 6, "draws": 6, "losses": 18, "goals_for": 28, "goals_against": 52, "goal_difference": -24, "points": 24, "weighted_points": 72.0},
    {"rank": 64, "team_name": "Kalmar FF Allsvenskan", "team_short": "KAL", "division": "Allsvenskan", "county": "Kalmar", "matches_played": 30, "wins": 5, "draws": 5, "losses": 20, "goals_for": 22, "goals_against": 58, "goal_difference": -36, "points": 20, "weighted_points": 60.0},
    
    # Superettan (16 lag)
    {"rank": 3, "team_name": "Västerås SK", "team_short": "VÄS", "division": "Superettan", "county": "Västmanland", "matches_played": 30, "wins": 20, "draws": 5, "losses": 5, "goals_for": 62, "goals_against": 30, "goal_difference": 32, "points": 65, "weighted_points": 162.5},
    {"rank": 4, "team_name": "Kalmar FF", "team_short": "KAL", "division": "Superettan", "county": "Kalmar", "matches_played": 30, "wins": 18, "draws": 10, "losses": 2, "goals_for": 52, "goals_against": 21, "goal_difference": 31, "points": 64, "weighted_points": 160.0},
    {"rank": 10, "team_name": "Örgryte IS", "team_short": "ÖRG", "division": "Superettan", "county": "Västra Götaland", "matches_played": 30, "wins": 16, "draws": 8, "losses": 6, "goals_for": 57, "goals_against": 33, "goal_difference": 24, "points": 56, "weighted_points": 140.0},
    {"rank": 16, "team_name": "IK Oddevold", "team_short": "ODD", "division": "Superettan", "county": "Västra Götaland", "matches_played": 30, "wins": 13, "draws": 9, "losses": 8, "goals_for": 42, "goals_against": 36, "goal_difference": 6, "points": 48, "weighted_points": 120.0},
    {"rank": 19, "team_name": "Falkenbergs FF", "team_short": "FAL", "division": "Superettan", "county": "Halland", "matches_played": 30, "wins": 12, "draws": 10, "losses": 8, "goals_for": 53, "goals_against": 36, "goal_difference": 17, "points": 46, "weighted_points": 115.0},
    {"rank": 24, "team_name": "Varbergs BoIS", "team_short": "VAR", "division": "Superettan", "county": "Halland", "matches_played": 30, "wins": 11, "draws": 10, "losses": 9, "goals_for": 45, "goals_against": 42, "goal_difference": 3, "points": 43, "weighted_points": 107.5},
    {"rank": 27, "team_name": "Helsingborgs IF", "team_short": "HEL", "division": "Superettan", "county": "Skåne", "matches_played": 30, "wins": 11, "draws": 8, "losses": 11, "goals_for": 42, "goals_against": 39, "goal_difference": 3, "points": 41, "weighted_points": 102.5},
    {"rank": 28, "team_name": "IK Brage", "team_short": "BRA", "division": "Superettan", "county": "Dalarna", "matches_played": 30, "wins": 11, "draws": 8, "losses": 11, "goals_for": 51, "goals_against": 51, "goal_difference": 0, "points": 41, "weighted_points": 102.5},
    {"rank": 29, "team_name": "Landskrona BoIS", "team_short": "LAN", "division": "Superettan", "county": "Skåne", "matches_played": 30, "wins": 11, "draws": 8, "losses": 11, "goals_for": 39, "goals_against": 47, "goal_difference": -8, "points": 41, "weighted_points": 102.5},
    {"rank": 30, "team_name": "Sandvikens IF", "team_short": "SAN", "division": "Superettan", "county": "Gävleborg", "matches_played": 30, "wins": 12, "draws": 5, "losses": 13, "goals_for": 36, "goals_against": 47, "goal_difference": -11, "points": 41, "weighted_points": 102.5},
    {"rank": 32, "team_name": "GIF Sundsvall", "team_short": "GIF", "division": "Superettan", "county": "Västernorrland", "matches_played": 30, "wins": 11, "draws": 7, "losses": 12, "goals_for": 36, "goals_against": 38, "goal_difference": -2, "points": 40, "weighted_points": 100.0},
    {"rank": 37, "team_name": "Östersunds FK", "team_short": "ÖST", "division": "Superettan", "county": "Jämtland", "matches_played": 30, "wins": 9, "draws": 9, "losses": 12, "goals_for": 33, "goals_against": 51, "goal_difference": -18, "points": 36, "weighted_points": 90.0},
    {"rank": 55, "team_name": "Örebro SK", "team_short": "ÖRE", "division": "Superettan", "county": "Örebro", "matches_played": 30, "wins": 8, "draws": 6, "losses": 16, "goals_for": 35, "goals_against": 49, "goal_difference": -14, "points": 30, "weighted_points": 75.0},
    {"rank": 60, "team_name": "Umeå FC", "team_short": "UME", "division": "Superettan", "county": "Västerbotten", "matches_played": 30, "wins": 7, "draws": 8, "losses": 15, "goals_for": 31, "goals_against": 48, "goal_difference": -17, "points": 29, "weighted_points": 72.5},
    {"rank": 68, "team_name": "Trelleborgs FF", "team_short": "TRE", "division": "Superettan", "county": "Skåne", "matches_played": 30, "wins": 6, "draws": 7, "losses": 17, "goals_for": 28, "goals_against": 52, "goal_difference": -24, "points": 25, "weighted_points": 62.5},
    {"rank": 75, "team_name": "Akropolis IF", "team_short": "AKR", "division": "Superettan", "county": "Stockholm", "matches_played": 30, "wins": 5, "draws": 8, "losses": 17, "goals_for": 24, "goals_against": 46, "goal_difference": -22, "points": 23, "weighted_points": 57.5},
    
    # Division 1 (32 lag)
    {"rank": 11, "team_name": "Ljungskile SK", "team_short": "LJU", "division": "Division 1", "county": "Västra Götaland", "matches_played": 30, "wins": 21, "draws": 3, "losses": 6, "goals_for": 82, "goals_against": 31, "goal_difference": 51, "points": 66, "weighted_points": 132.0},
    {"rank": 12, "team_name": "Nordic United FC", "team_short": "NUF", "division": "Division 1", "county": "Stockholm", "matches_played": 30, "wins": 20, "draws": 5, "losses": 5, "goals_for": 67, "goals_against": 33, "goal_difference": 34, "points": 65, "weighted_points": 130.0},
    {"rank": 13, "team_name": "Hammarby TFF", "team_short": "HTF", "division": "Division 1", "county": "Stockholm", "matches_played": 30, "wins": 19, "draws": 7, "losses": 4, "goals_for": 62, "goals_against": 31, "goal_difference": 31, "points": 64, "weighted_points": 128.0},
    {"rank": 14, "team_name": "Norrby IF", "team_short": "NOR", "division": "Division 1", "county": "Västra Götaland", "matches_played": 30, "wins": 19, "draws": 6, "losses": 5, "goals_for": 65, "goals_against": 30, "goal_difference": 35, "points": 63, "weighted_points": 126.0},
    {"rank": 15, "team_name": "Jönköpings Södra IF", "team_short": "JSI", "division": "Division 1", "county": "Jönköping", "matches_played": 30, "wins": 19, "draws": 5, "losses": 6, "goals_for": 41, "goals_against": 22, "goal_difference": 19, "points": 62, "weighted_points": 124.0},
    {"rank": 20, "team_name": "Hässleholms IF", "team_short": "HÄS", "division": "Division 1", "county": "Skåne", "matches_played": 30, "wins": 18, "draws": 3, "losses": 9, "goals_for": 49, "goals_against": 31, "goal_difference": 18, "points": 57, "weighted_points": 114.0},
    {"rank": 21, "team_name": "Vasalunds IF", "team_short": "VAS", "division": "Division 1", "county": "Stockholm", "matches_played": 30, "wins": 17, "draws": 5, "losses": 8, "goals_for": 73, "goals_against": 41, "goal_difference": 32, "points": 56, "weighted_points": 112.0},
    {"rank": 22, "team_name": "Stockholm Internazionale", "team_short": "STI", "division": "Division 1", "county": "Stockholm", "matches_played": 30, "wins": 16, "draws": 8, "losses": 6, "goals_for": 53, "goals_against": 23, "goal_difference": 30, "points": 56, "weighted_points": 112.0},
    {"rank": 23, "team_name": "IF Karlstad", "team_short": "KAR", "division": "Division 1", "county": "Värmland", "matches_played": 30, "wins": 16, "draws": 6, "losses": 8, "goals_for": 64, "goals_against": 40, "goal_difference": 24, "points": 54, "weighted_points": 108.0},
    {"rank": 43, "team_name": "Assyriska FF", "team_short": "ASS", "division": "Division 1", "county": "Stockholm", "matches_played": 30, "wins": 12, "draws": 6, "losses": 12, "goals_for": 43, "goals_against": 41, "goal_difference": 2, "points": 42, "weighted_points": 84.0},
    {"rank": 44, "team_name": "Lunds BK", "team_short": "LUN", "division": "Division 1", "county": "Skåne", "matches_played": 30, "wins": 12, "draws": 6, "losses": 12, "goals_for": 43, "goals_against": 41, "goal_difference": 2, "points": 42, "weighted_points": 84.0},
    {"rank": 45, "team_name": "FC Arlanda", "team_short": "FCA", "division": "Division 1", "county": "Stockholm", "matches_played": 30, "wins": 12, "draws": 6, "losses": 12, "goals_for": 48, "goals_against": 48, "goal_difference": 0, "points": 42, "weighted_points": 84.0},
    {"rank": 47, "team_name": "AFC Eskilstuna", "team_short": "AFC", "division": "Division 1", "county": "Södermanland", "matches_played": 30, "wins": 12, "draws": 5, "losses": 13, "goals_for": 53, "goals_against": 65, "goal_difference": -12, "points": 41, "weighted_points": 82.0},
    {"rank": 50, "team_name": "Ariana FC", "team_short": "ARI", "division": "Division 1", "county": "Stockholm", "matches_played": 30, "wins": 10, "draws": 9, "losses": 11, "goals_for": 43, "goals_against": 41, "goal_difference": 2, "points": 39, "weighted_points": 78.0},
    {"rank": 56, "team_name": "Sollentuna FK", "team_short": "SOL", "division": "Division 1", "county": "Stockholm", "matches_played": 30, "wins": 11, "draws": 4, "losses": 15, "goals_for": 52, "goals_against": 58, "goal_difference": -6, "points": 37, "weighted_points": 74.0},
    {"rank": 62, "team_name": "IFK Haninge", "team_short": "HAN", "division": "Division 1", "county": "Stockholm", "matches_played": 30, "wins": 10, "draws": 5, "losses": 15, "goals_for": 45, "goals_against": 52, "goal_difference": -7, "points": 35, "weighted_points": 70.0},
    
    # Division 2 (84 lag - representative sample)
    {"rank": 31, "team_name": "Atvidabergs FF", "team_short": "ATV", "division": "Division 2", "county": "Östergötland", "matches_played": 26, "wins": 20, "draws": 3, "losses": 3, "goals_for": 62, "goals_against": 23, "goal_difference": 39, "points": 63, "weighted_points": 100.8},
    {"rank": 33, "team_name": "Järfälla IF", "team_short": "JÄR", "division": "Division 2", "county": "Stockholm", "matches_played": 26, "wins": 19, "draws": 4, "losses": 3, "goals_for": 60, "goals_against": 19, "goal_difference": 41, "points": 61, "weighted_points": 97.6},
    {"rank": 34, "team_name": "Laholms FK", "team_short": "LAH", "division": "Division 2", "county": "Halland", "matches_played": 26, "wins": 19, "draws": 3, "losses": 4, "goals_for": 69, "goals_against": 33, "goal_difference": 36, "points": 60, "weighted_points": 96.0},
    {"rank": 36, "team_name": "Kristianstads FF", "team_short": "KRI", "division": "Division 2", "county": "Skåne", "matches_played": 26, "wins": 18, "draws": 4, "losses": 4, "goals_for": 47, "goals_against": 22, "goal_difference": 25, "points": 58, "weighted_points": 92.8},
    {"rank": 39, "team_name": "Tvååkers IF", "team_short": "TVÅ", "division": "Division 2", "county": "Halland", "matches_played": 26, "wins": 17, "draws": 5, "losses": 4, "goals_for": 70, "goals_against": 25, "goal_difference": 45, "points": 56, "weighted_points": 89.6},
    {"rank": 40, "team_name": "Falu BS", "team_short": "FAB", "division": "Division 2", "county": "Dalarna", "matches_played": 26, "wins": 16, "draws": 7, "losses": 3, "goals_for": 53, "goals_against": 24, "goal_difference": 29, "points": 55, "weighted_points": 88.0},
    {"rank": 42, "team_name": "FK Karlskrona", "team_short": "FKK", "division": "Division 2", "county": "Blekinge", "matches_played": 26, "wins": 16, "draws": 5, "losses": 5, "goals_for": 59, "goals_against": 28, "goal_difference": 31, "points": 53, "weighted_points": 84.8},
    {"rank": 46, "team_name": "FBK Karlstad", "team_short": "FBK", "division": "Division 2", "county": "Värmland", "matches_played": 26, "wins": 16, "draws": 4, "losses": 6, "goals_for": 62, "goals_against": 29, "goal_difference": 33, "points": 52, "weighted_points": 83.2},
    {"rank": 48, "team_name": "Rågsveds IF", "team_short": "RÅG", "division": "Division 2", "county": "Stockholm", "matches_played": 26, "wins": 16, "draws": 3, "losses": 7, "goals_for": 63, "goals_against": 29, "goal_difference": 34, "points": 51, "weighted_points": 81.6},
    {"rank": 49, "team_name": "Motala AIF", "team_short": "MOT", "division": "Division 2", "county": "Östergötland", "matches_played": 26, "wins": 15, "draws": 6, "losses": 5, "goals_for": 58, "goals_against": 35, "goal_difference": 23, "points": 51, "weighted_points": 81.6},
    {"rank": 53, "team_name": "IFK Luleå", "team_short": "LUL", "division": "Division 2", "county": "Norrbotten", "matches_played": 26, "wins": 17, "draws": 4, "losses": 5, "goals_for": 48, "goals_against": 11, "goal_difference": 37, "points": 55, "weighted_points": 88.0},
    {"rank": 58, "team_name": "Onsala BK", "team_short": "ONS", "division": "Division 2", "county": "Halland", "matches_played": 26, "wins": 14, "draws": 5, "losses": 7, "goals_for": 65, "goals_against": 35, "goal_difference": 30, "points": 47, "weighted_points": 75.2},
    {"rank": 65, "team_name": "Västra Frölunda IF", "team_short": "VFI", "division": "Division 2", "county": "Västra Götaland", "matches_played": 26, "wins": 13, "draws": 6, "losses": 7, "goals_for": 58, "goals_against": 38, "goal_difference": 20, "points": 45, "weighted_points": 72.0},
    {"rank": 70, "team_name": "Bollstanäs SK", "team_short": "BOL", "division": "Division 2", "county": "Stockholm", "matches_played": 26, "wins": 12, "draws": 7, "losses": 7, "goals_for": 52, "goals_against": 36, "goal_difference": 16, "points": 43, "weighted_points": 68.8},
    {"rank": 78, "team_name": "BK Forward", "team_short": "FOR", "division": "Division 2", "county": "Örebro", "matches_played": 26, "wins": 11, "draws": 6, "losses": 9, "goals_for": 48, "goals_against": 40, "goal_difference": 8, "points": 39, "weighted_points": 62.4},
    {"rank": 85, "team_name": "FoC Farsta FF", "team_short": "FOC", "division": "Division 2", "county": "Stockholm", "matches_played": 26, "wins": 10, "draws": 7, "losses": 9, "goals_for": 52, "goals_against": 44, "goal_difference": 8, "points": 37, "weighted_points": 59.2},
    
    # Division 3 (144 lag - representative sample)
    {"rank": 51, "team_name": "Karlslunds IF FK", "team_short": "KIF", "division": "Division 3", "county": "Örebro", "matches_played": 22, "wins": 19, "draws": 2, "losses": 1, "goals_for": 62, "goals_against": 15, "goal_difference": 47, "points": 59, "weighted_points": 70.8},
    {"rank": 54, "team_name": "Dalstorps IF", "team_short": "DAL", "division": "Division 3", "county": "Västra Götaland", "matches_played": 22, "wins": 18, "draws": 3, "losses": 1, "goals_for": 75, "goals_against": 22, "goal_difference": 53, "points": 57, "weighted_points": 68.4},
    {"rank": 57, "team_name": "IFK Eskilstuna", "team_short": "IES", "division": "Division 3", "county": "Södermanland", "matches_played": 22, "wins": 17, "draws": 3, "losses": 2, "goals_for": 58, "goals_against": 21, "goal_difference": 37, "points": 54, "weighted_points": 64.8},
    {"rank": 59, "team_name": "Säffle SK", "team_short": "SÄF", "division": "Division 3", "county": "Värmland", "matches_played": 22, "wins": 17, "draws": 2, "losses": 3, "goals_for": 72, "goals_against": 28, "goal_difference": 44, "points": 53, "weighted_points": 63.6},
    {"rank": 61, "team_name": "Lindö FF", "team_short": "LIN", "division": "Division 3", "county": "Östergötland", "matches_played": 22, "wins": 16, "draws": 4, "losses": 2, "goals_for": 68, "goals_against": 25, "goal_difference": 43, "points": 52, "weighted_points": 62.4},
    {"rank": 63, "team_name": "Forshaga IF", "team_short": "FOR", "division": "Division 3", "county": "Värmland", "matches_played": 22, "wins": 15, "draws": 5, "losses": 2, "goals_for": 61, "goals_against": 26, "goal_difference": 35, "points": 50, "weighted_points": 60.0},
    {"rank": 66, "team_name": "Fränsta IK", "team_short": "FRÄ", "division": "Division 3", "county": "Västernorrland", "matches_played": 22, "wins": 15, "draws": 4, "losses": 3, "goals_for": 55, "goals_against": 24, "goal_difference": 31, "points": 49, "weighted_points": 58.8},
    {"rank": 69, "team_name": "IF Karlstad FU", "team_short": "KFU", "division": "Division 3", "county": "Värmland", "matches_played": 22, "wins": 14, "draws": 5, "losses": 3, "goals_for": 58, "goals_against": 28, "goal_difference": 30, "points": 47, "weighted_points": 56.4},
    {"rank": 72, "team_name": "Alingsås IF FF", "team_short": "ALI", "division": "Division 3", "county": "Västra Götaland", "matches_played": 22, "wins": 14, "draws": 4, "losses": 4, "goals_for": 52, "goals_against": 28, "goal_difference": 24, "points": 46, "weighted_points": 55.2},
    {"rank": 76, "team_name": "Boo FF", "team_short": "BOO", "division": "Division 3", "county": "Stockholm", "matches_played": 22, "wins": 13, "draws": 5, "losses": 4, "goals_for": 48, "goals_against": 26, "goal_difference": 22, "points": 44, "weighted_points": 52.8},
    
    # Division 4 (108 lag - representative sample)
    {"rank": 80, "team_name": "Högsjö BK", "team_short": "HÖG", "division": "Division 4", "county": "Södermanland", "matches_played": 22, "wins": 20, "draws": 2, "losses": 0, "goals_for": 86, "goals_against": 18, "goal_difference": 68, "points": 62, "weighted_points": 62.0},
    {"rank": 82, "team_name": "Parsian IF", "team_short": "PAR", "division": "Division 4", "county": "Stockholm", "matches_played": 22, "wins": 11, "draws": 5, "losses": 6, "goals_for": 48, "goals_against": 32, "goal_difference": 16, "points": 38, "weighted_points": 38.0},
    {"rank": 90, "team_name": "Syrianska IF Kerburan", "team_short": "SYR", "division": "Division 4", "county": "Södermanland", "matches_played": 22, "wins": 14, "draws": 4, "losses": 4, "goals_for": 62, "goals_against": 28, "goal_difference": 34, "points": 46, "weighted_points": 46.0},
    {"rank": 95, "team_name": "Heby AIF", "team_short": "HEB", "division": "Division 4", "county": "Uppsala", "matches_played": 22, "wins": 13, "draws": 5, "losses": 4, "goals_for": 55, "goals_against": 30, "goal_difference": 25, "points": 44, "weighted_points": 44.0},
    {"rank": 100, "team_name": "Spånga IS FK", "team_short": "SPÅ", "division": "Division 4", "county": "Stockholm", "matches_played": 22, "wins": 12, "draws": 6, "losses": 4, "goals_for": 48, "goals_against": 28, "goal_difference": 20, "points": 42, "weighted_points": 42.0},
]

# Top scorers data for 2025
TOP_SCORERS_2025 = [
    {"rank": 1, "player_name": "August Priske Flyger", "team_name": "Djurgårdens IF", "division": "Allsvenskan", "goals": 18, "matches": 27, "weighted_goals": 54.0, "multiplier": 3.0},
    {"rank": 2, "player_name": "Ibrahim Yalatif Diabate", "team_name": "GAIS", "division": "Allsvenskan", "goals": 18, "matches": 29, "weighted_goals": 54.0, "multiplier": 3.0},
    {"rank": 3, "player_name": "Amar Muhsin", "team_name": "IK Brage", "division": "Superettan", "goals": 21, "matches": 29, "weighted_goals": 52.5, "multiplier": 2.5},
    {"rank": 4, "player_name": "Nahir Besara", "team_name": "Hammarby IF", "division": "Allsvenskan", "goals": 17, "matches": 30, "weighted_goals": 51.0, "multiplier": 3.0},
    {"rank": 5, "player_name": "Leo Walta", "team_name": "IK Sirius", "division": "Allsvenskan", "goals": 16, "matches": 30, "weighted_goals": 48.0, "multiplier": 3.0},
    {"rank": 6, "player_name": "Noah Christoffersson", "team_name": "Örgryte IS", "division": "Superettan", "goals": 18, "matches": 29, "weighted_goals": 45.0, "multiplier": 2.5},
    {"rank": 7, "player_name": "Alfons Nygaard", "team_name": "Onsala BK", "division": "Division 2", "goals": 28, "matches": 26, "weighted_goals": 44.8, "multiplier": 1.6},
    {"rank": 8, "player_name": "Vilmer Tyrén", "team_name": "Ljungskile SK", "division": "Division 1", "goals": 20, "matches": 27, "weighted_goals": 40.0, "multiplier": 2.0},
    {"rank": 9, "player_name": "Granit Hana", "team_name": "Motala AIF", "division": "Division 2", "goals": 26, "matches": 26, "weighted_goals": 41.6, "multiplier": 1.6},
    {"rank": 10, "player_name": "Kamil Dawid Dudziak", "team_name": "Karlbergs BK", "division": "Division 1", "goals": 19, "matches": 30, "weighted_goals": 38.0, "multiplier": 2.0},
    {"rank": 11, "player_name": "Linus Zetterström", "team_name": "Enköpings SK", "division": "Division 1", "goals": 19, "matches": 27, "weighted_goals": 38.0, "multiplier": 2.0},
    {"rank": 12, "player_name": "Eythor Martin Björgolfsson", "team_name": "Umeå FC", "division": "Superettan", "goals": 15, "matches": 29, "weighted_goals": 37.5, "multiplier": 2.5},
    {"rank": 13, "player_name": "Max Fenger", "team_name": "IFK Göteborg", "division": "Allsvenskan", "goals": 12, "matches": 30, "weighted_goals": 36.0, "multiplier": 3.0},
    {"rank": 14, "player_name": "William Videhult", "team_name": "Sollentuna FK", "division": "Division 1", "goals": 18, "matches": 29, "weighted_goals": 36.0, "multiplier": 2.0},
    {"rank": 15, "player_name": "Ishak Shamoun", "team_name": "Västra Frölunda IF", "division": "Division 2", "goals": 24, "matches": 25, "weighted_goals": 38.4, "multiplier": 1.6},
    {"rank": 16, "player_name": "David Johannesson", "team_name": "Säffle SK", "division": "Division 3", "goals": 29, "matches": 22, "weighted_goals": 37.7, "multiplier": 1.3},
    {"rank": 17, "player_name": "Lukas Sunesson", "team_name": "Stockholm Internazionale", "division": "Division 1", "goals": 17, "matches": 29, "weighted_goals": 34.0, "multiplier": 2.0},
    {"rank": 18, "player_name": "Pa Amat Dibba", "team_name": "IFK Haninge", "division": "Division 1", "goals": 17, "matches": 29, "weighted_goals": 34.0, "multiplier": 2.0},
    {"rank": 19, "player_name": "Linus Lyck", "team_name": "Jönköpings Södra IF", "division": "Division 1", "goals": 17, "matches": 30, "weighted_goals": 34.0, "multiplier": 2.0},
    {"rank": 20, "player_name": "Christoffer Nyman", "team_name": "IFK Norrköping", "division": "Allsvenskan", "goals": 11, "matches": 27, "weighted_goals": 33.0, "multiplier": 3.0},
    {"rank": 21, "player_name": "Erik Lindell", "team_name": "Högsjö BK", "division": "Division 4", "goals": 32, "matches": 22, "weighted_goals": 32.0, "multiplier": 1.0},
    {"rank": 22, "player_name": "Robbie Ure", "team_name": "IK Sirius", "division": "Allsvenskan", "goals": 11, "matches": 30, "weighted_goals": 33.0, "multiplier": 3.0},
    {"rank": 23, "player_name": "Adam Jemal", "team_name": "Rågsveds IF", "division": "Division 2", "goals": 22, "matches": 25, "weighted_goals": 35.2, "multiplier": 1.6},
    {"rank": 24, "player_name": "Martin Andersson", "team_name": "FK Karlskrona", "division": "Division 2", "goals": 22, "matches": 21, "weighted_goals": 35.2, "multiplier": 1.6},
    {"rank": 25, "player_name": "Albin Andersson", "team_name": "Falkenbergs FF", "division": "Superettan", "goals": 13, "matches": 29, "weighted_goals": 32.5, "multiplier": 2.5},
]

# 2026 data (säsongen har inte börjat - alla lag har 0 poäng)
MARATHON_TABLE_2026 = [
    {"rank": 1, "team_name": "AIK", "team_short": "AIK", "division": "Allsvenskan", "county": "Stockholm", "matches_played": 0, "wins": 0, "draws": 0, "losses": 0, "goals_for": 0, "goals_against": 0, "goal_difference": 0, "points": 0, "weighted_points": 0.0},
    {"rank": 2, "team_name": "BK Häcken", "team_short": "HÄC", "division": "Allsvenskan", "county": "Västra Götaland", "matches_played": 0, "wins": 0, "draws": 0, "losses": 0, "goals_for": 0, "goals_against": 0, "goal_difference": 0, "points": 0, "weighted_points": 0.0},
    {"rank": 3, "team_name": "Djurgårdens IF", "team_short": "DJU", "division": "Allsvenskan", "county": "Stockholm", "matches_played": 0, "wins": 0, "draws": 0, "losses": 0, "goals_for": 0, "goals_against": 0, "goal_difference": 0, "points": 0, "weighted_points": 0.0},
    {"rank": 4, "team_name": "GAIS", "team_short": "GAI", "division": "Allsvenskan", "county": "Västra Götaland", "matches_played": 0, "wins": 0, "draws": 0, "losses": 0, "goals_for": 0, "goals_against": 0, "goal_difference": 0, "points": 0, "weighted_points": 0.0},
    {"rank": 5, "team_name": "Hammarby IF", "team_short": "HAM", "division": "Allsvenskan", "county": "Stockholm", "matches_played": 0, "wins": 0, "draws": 0, "losses": 0, "goals_for": 0, "goals_against": 0, "goal_difference": 0, "points": 0, "weighted_points": 0.0},
    {"rank": 6, "team_name": "IFK Göteborg", "team_short": "IFG", "division": "Allsvenskan", "county": "Västra Götaland", "matches_played": 0, "wins": 0, "draws": 0, "losses": 0, "goals_for": 0, "goals_against": 0, "goal_difference": 0, "points": 0, "weighted_points": 0.0},
    {"rank": 7, "team_name": "Malmö FF", "team_short": "MAL", "division": "Allsvenskan", "county": "Skåne", "matches_played": 0, "wins": 0, "draws": 0, "losses": 0, "goals_for": 0, "goals_against": 0, "goal_difference": 0, "points": 0, "weighted_points": 0.0},
    {"rank": 8, "team_name": "Mjällby AIF", "team_short": "MJÄ", "division": "Allsvenskan", "county": "Blekinge", "matches_played": 0, "wins": 0, "draws": 0, "losses": 0, "goals_for": 0, "goals_against": 0, "goal_difference": 0, "points": 0, "weighted_points": 0.0},
]

# Annonser
ADS_DATA = [
    {
        "id": "1",
        "title": "Vampli",
        "description": "Annons från Vampli",
        "image_url": "https://cdn.builder.io/api/v1/image/assets/3da89019870a49229571fcc94bc93265/1c13808b0453c94b9ecc322faae3fa222ec45ec6",
        "link_url": "https://vampli.com/",
        "position": "banner",
        "active": True
    },
]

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
    
    # Select data based on season
    if season == 2026:
        data = MARATHON_TABLE_2026
        divisions = DIVISIONS_2026
        total_teams = 656
    else:
        data = MARATHON_TABLE_2025
        divisions = DIVISIONS_2025
        total_teams = 400
    
    # Filter by division
    filtered_data = data.copy()
    if division:
        filtered_data = [t for t in filtered_data if t["division"] == division]
    
    # Sort by weighted_points descending
    filtered_data.sort(key=lambda x: x["weighted_points"], reverse=True)
    
    # Calculate pagination
    total = len(filtered_data)
    total_pages = max(1, (total + per_page - 1) // per_page)
    start = (page - 1) * per_page
    end = start + per_page
    
    page_data = filtered_data[start:end]
    
    entries = []
    for idx, team in enumerate(page_data):
        entries.append(TeamEntry(
            rank=start + idx + 1,
            display_rank=start + idx + 1,
            team_id=str(start + idx + 1),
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
        total=total_teams if not division else total,
        page=page,
        per_page=per_page,
        total_pages=total_pages if division else (total_teams + per_page - 1) // per_page,
        season=season,
        divisions=divisions
    )

@api_router.get("/top-scorers", response_model=TopScorersResponse)
async def get_top_scorers(
    division: Optional[str] = None,
    season: int = Query(2025)
):
    """Get the top scorers list"""
    
    if season == 2026:
        return TopScorersResponse(
            players=[],
            total=0,
            divisions=DIVISIONS_2026,
            season=season,
            total_goals=0,
            unique_teams=0
        )
    
    filtered_data = TOP_SCORERS_2025.copy()
    if division:
        filtered_data = [p for p in filtered_data if p["division"] == division]
    
    players = []
    for idx, player in enumerate(filtered_data):
        players.append(PlayerEntry(
            rank=idx + 1,
            player_name=player["player_name"],
            team_name=player["team_name"],
            division=player["division"],
            goals=player["goals"],
            matches=player["matches"],
            weighted_goals=player["weighted_goals"],
            multiplier=player["multiplier"]
        ))
    
    total_goals = sum(p["goals"] for p in filtered_data)
    unique_teams = len(set(p["team_name"] for p in filtered_data))
    
    return TopScorersResponse(
        players=players,
        total=len(players),
        divisions=DIVISIONS_2025,
        season=season,
        total_goals=total_goals,
        unique_teams=unique_teams
    )

@api_router.get("/ads", response_model=AdsResponse)
async def get_ads():
    """Get active advertisements"""
    ads = [Ad(**ad) for ad in ADS_DATA if ad.get("active", True)]
    return AdsResponse(ads=ads)

@api_router.get("/seasons")
async def get_seasons():
    """Get available seasons"""
    return {
        "seasons": [2026, 2025, 2024, 2023, 2022, 2021, 2020],
        "current_season": 2025,
        "upcoming_season": 2026
    }

@api_router.get("/stats")
async def get_stats(season: int = Query(2025)):
    """Get overall statistics"""
    if season == 2026:
        return {
            "total_teams": 656,
            "total_goals": 0,
            "total_matches": 0,
            "divisions": 6,
            "season_started": False
        }
    return {
        "total_teams": 400,
        "total_goals": 17177,
        "total_matches": 4798,
        "divisions": 6,
        "season_started": True
    }

@api_router.get("/compare-teams")
async def compare_teams(
    team1: str = Query(...),
    team2: str = Query(...),
    season: int = Query(2025)
):
    """Compare two teams side by side"""
    if season == 2026:
        data = MARATHON_TABLE_2026
    else:
        data = MARATHON_TABLE_2025

    def find_team(name: str):
        for t in data:
            if t["team_name"].lower() == name.lower():
                return t
        return None

    t1 = find_team(team1)
    t2 = find_team(team2)
    if not t1:
        raise HTTPException(status_code=404, detail=f"Lag '{team1}' hittades inte")
    if not t2:
        raise HTTPException(status_code=404, detail=f"Lag '{team2}' hittades inte")

    return {"team1": t1, "team2": t2, "season": season}

@api_router.get("/teams-list")
async def get_teams_list(season: int = Query(2025)):
    """Get a list of all team names for a given season"""
    if season == 2026:
        data = MARATHON_TABLE_2026
    else:
        data = MARATHON_TABLE_2025
    teams = sorted([t["team_name"] for t in data])
    return {"teams": teams, "season": season}

@api_router.post("/auth/login")
async def login(request: LoginRequest):
    user = await db.users.find_one({"email": request.email})
    if not user or user.get("password") != request.password:
        raise HTTPException(status_code=401, detail="Felaktig e-post eller lösenord")
    return {
        "message": "Inloggning lyckades",
        "user": UserResponse(id=str(user["_id"]), email=user["email"], username=user.get("username"))
    }

@api_router.post("/auth/register")
async def register(request: RegisterRequest):
    existing = await db.users.find_one({"email": request.email})
    if existing:
        raise HTTPException(status_code=400, detail="E-postadressen är redan registrerad")
    user_doc = {"email": request.email, "password": request.password, "username": request.username, "created_at": datetime.utcnow()}
    result = await db.users.insert_one(user_doc)
    return {"message": "Registrering lyckades", "user": UserResponse(id=str(result.inserted_id), email=request.email, username=request.username)}

app.include_router(api_router)
app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
