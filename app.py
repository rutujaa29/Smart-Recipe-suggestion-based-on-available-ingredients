import streamlit as st
import json

# Set page title and configuration - THIS MUST BE THE FIRST STREAMLIT COMMAND
st.set_page_config(
    page_title="Smart Recipe Suggestions",
    layout="wide",
    initial_sidebar_state="collapsed",
    page_icon="🍳"
)

import pandas as pd
import os
import spacy
from datetime import datetime
from googleapiclient.discovery import build
import urllib.parse
import requests
import re

# Initialize session state
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
if 'current_user' not in st.session_state:
    st.session_state.current_user = None
if 'page' not in st.session_state:
    st.session_state.page = 'login'  # Start with login page

# Handle page routing from URL parameters
params = st.query_params
if 'page' in params:
    st.session_state.page = params['page']

# Clear URL parameters if they exist
if params:
    st.query_params.clear()

# Constants
RECIPE_DATA_FILE = "dataset/Food Ingredients and Recipe Dataset with Image Name Mapping.csv"
BLINKIT_ICON_URL = "https://blinkit.com/images/faviconNew-c5c3a2f1.ico"
USDA_API_KEY = "biZ67U2Z79M0zijRwoj1JoEmf2LceikGNZT3cLgw"
USERS_FILE = "users.csv"
SEARCH_HISTORY_FILE = "search_history.json"
BLINKIT_CACHE_FILE = "blinkit_cache.json"

# Load or create users file
if not os.path.exists(USERS_FILE):
    pd.DataFrame(columns=['username', 'password', 'email']).to_csv(USERS_FILE, index=False)
users_df = pd.read_csv(USERS_FILE)

# Load NLP model
try:
    nlp = spacy.load('en_core_web_sm')
except:
    import subprocess
    subprocess.run(['python', '-m', 'spacy', 'download', 'en_core_web_sm'])
    nlp = spacy.load('en_core_web_sm')

# YouTube API configuration
YOUTUBE_API_KEY = "AIzaSyBpArOLtVWFEyggZpNmrM6_zdJUlE3j2SM"
youtube = build('youtube', 'v3', developerKey=YOUTUBE_API_KEY)

# Load recipe data
if os.path.exists(RECIPE_DATA_FILE):
    recipes_df = pd.read_csv(RECIPE_DATA_FILE)
else:
    st.error(f"Recipe dataset '{RECIPE_DATA_FILE}' not found!")
    st.stop()

# Daily recommended values (per 100g)
DAILY_VALUES = {
    "calories": 2000,
    "protein": 50,
    "fat": 65,
    "carbs": 300,
    "fiber": 25,
    "sugar": 50,
    "sodium": 2300,
    "calcium": 1000,
    "iron": 18,
    "vitamin_c": 90,
    "vitamin_a": 900
}

# Load or initialize search history
if not os.path.exists(SEARCH_HISTORY_FILE):
    with open(SEARCH_HISTORY_FILE, 'w') as f:
        json.dump({}, f)
with open(SEARCH_HISTORY_FILE, 'r') as f:
    try:
        search_history = json.load(f)
    except Exception:
        search_history = {}

# Load or initialize Blinkit cache
if not os.path.exists(BLINKIT_CACHE_FILE):
    with open(BLINKIT_CACHE_FILE, 'w') as f:
        json.dump({}, f)
with open(BLINKIT_CACHE_FILE, 'r') as f:
    try:
        blinkit_cache = json.load(f)
    except Exception:
        blinkit_cache = {}

# Helper to update search history
def add_to_search_history(username, ingredients):
    if not username:
        return
    if username not in search_history:
        search_history[username] = []
    # Avoid duplicates in a row
    if len(search_history[username]) == 0 or search_history[username][-1] != ingredients:
        search_history[username].append(ingredients)
    # Keep only last 5
    search_history[username] = search_history[username][-5:]
    with open(SEARCH_HISTORY_FILE, 'w') as f:
        json.dump(search_history, f)

# Custom CSS with mint theme
st.markdown("""
    <style>
        :root {
            --mint-light: #e0f4f0;
            --mint-medium: #7fcfba;
            --mint-dark: #6bb5a2;
            --white: #ffffff;
            --text-primary: #333333;
            --text-secondary: #666666;
            --border-color: #e5e5e5;
        }
        
        .stApp {
            background-color: var(--mint-light) !important;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }
        
        .nav-container {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 1rem 2rem;
            background-color: var(--white);
            box-shadow: 0 2px 4px rgba(0,0,0,0.05);
            margin-bottom: 2rem;
            border-radius: 12px;
        }
        
        .nav-title {
            font-size: 1.5rem;
            font-weight: 600;
            color: var(--text-primary);
            padding: 0.5rem 0;
        }
        
        .nav-links {
            display: flex;
            gap: 1.5rem;
        }
        
        .nav-link {
            color: var(--text-secondary);
            text-decoration: none;
            font-weight: 500;
            transition: color 0.2s ease;
        }
        
        .nav-link:hover {
            color: var(--mint-medium);
        }
        
        .nav-link.active {
            color: var(--mint-dark);
        }
        
        .stTextInput > div > div > input,
        .stTextArea > div > div > textarea {
            background-color: var(--white);
            border: 1px solid var(--border-color);
            border-radius: 8px;
            padding: 12px;
            font-size: 0.95rem;
            color: var(--text-primary);
            transition: all 0.2s ease;
        }
        
        .stTextInput > div > div > input:focus,
        .stTextArea > div > div > textarea:focus {
            border-color: var(--mint-medium);
            box-shadow: 0 0 0 2px rgba(127, 207, 186, 0.2);
        }
        
        .stButton > button {
            background-color: var(--mint-medium);
            color: white;
            border: none;
            padding: 0.5rem 1rem;
            border-radius: 8px;
            font-weight: 500;
            transition: all 0.3s ease;
            width: 100%;
            margin: 0;
        }
        
        .stButton > button:hover {
            background-color: var(--mint-dark);
            transform: translateY(-1px);
        }
        
        .recipe-card {
            background-color: var(--white);
            padding: 24px;
            border-radius: 12px;
            margin: 16px 0;
            box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        }
        
        .video-card {
            background-color: var(--white);
            padding: 20px;
            border-radius: 12px;
            margin-top: 20px;
            border: 1px solid var(--border-color);
        }
        
        .missing-ingredients {
            background-color: var(--white);
            padding: 20px;
            border-radius: 12px;
            margin-top: 20px;
            border: 1px solid var(--border-color);
        }
        
        .blinkit-button {
            display: inline-flex;
            align-items: center;
            background-color: var(--mint-medium);
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 6px;
            cursor: pointer;
            font-size: 14px;
            transition: all 0.3s ease;
            text-decoration: none;
            margin-top: 10px;
        }
        
        .blinkit-button:hover {
            background-color: var(--mint-dark);
            transform: translateY(-1px);
        }
        
        .blinkit-icon {
            width: 24px;
            height: 24px;
            margin-right: 8px;
            object-fit: contain;
        }
        
        h1, h2, h3 {
            color: var(--text-primary);
        }
        
        p {
            color: var(--text-secondary);
            line-height: 1.6;
        }
        
        .nutrition-table {
            margin-top: 20px;
            background-color: var(--white);
            border-radius: 8px;
            overflow: hidden;
        }
        
        .login-container {
            max-width: 400px;
            margin: 2rem auto;
            padding: 2rem;
            background-color: var(--white);
            border-radius: 12px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        }
        
        .page-container {
            max-width: 800px;
            margin: 0 auto;
            padding: 2rem;
        }
        
        /* Add margin to the columns container */
        .row-widget.stHorizontal {
            margin-top: 1rem;
            margin-bottom: 1rem;
        }
    </style>
""", unsafe_allow_html=True)

def preprocess_ingredient(ingredient):
    """Preprocess ingredient text using NLP"""
    doc = nlp(ingredient.lower())
    lemmatized = [token.lemma_ for token in doc if not token.is_stop]
    return " ".join(lemmatized)

def search_recipes(user_input):
    """Search for recipes based on user ingredients and return top 5 most relevant matches"""
    user_ingredients = [ing.strip().lower() for ing in user_input.split(',')]
    
    # Filter recipes based on ingredients with relevance scoring
    matching_recipes = []
    for _, recipe in recipes_df.iterrows():
        recipe_ingredients = recipe['Cleaned_Ingredients'].lower().split(', ')
        # Calculate matching score
        matching_count = sum(1 for ing in user_ingredients if any(ing in r_ing for r_ing in recipe_ingredients))
        if matching_count > 0:
            # Calculate relevance score based on:
            # 1. Number of matching ingredients
            # 2. Ratio of matching ingredients to total recipe ingredients
            relevance_score = matching_count + (matching_count / len(recipe_ingredients))
            matching_recipes.append({
                'recipe': recipe,
                'score': relevance_score
            })
    
    # Sort by relevance score and take top 5
    matching_recipes.sort(key=lambda x: x['score'], reverse=True)
    top_recipes = matching_recipes[:5]
    
    # Convert to DataFrame
    if top_recipes:
        return pd.DataFrame([item['recipe'] for item in top_recipes])
    return pd.DataFrame()

def get_youtube_video(recipe_name):
    """Get YouTube video for recipe with error handling and caching"""
    try:
        # Check if we're already in quota exceeded state
        if 'youtube_quota_exceeded' in st.session_state and st.session_state.youtube_quota_exceeded:
            # Create a direct search URL as fallback
            encoded_query = urllib.parse.quote(f"how to make {recipe_name} recipe cooking tutorial")
            search_url = f"https://www.youtube.com/results?search_query={encoded_query}&sp=CAASBAgFEAE%253D"  # Filter for highly rated cooking videos
            return search_url, "Find Recipe Video", None, "YouTube", 0, 0

        # Optimize search query for recipe videos
        search_query = f"how to make {recipe_name} recipe cooking tutorial"
        
        try:
            # Make a specific search request for recipe videos
            search_response = youtube.search().list(
                q=search_query,
                part='id,snippet',
                maxResults=1,
                type='video',
                videoEmbeddable='true',
                videoCategoryId='26',  # How-to & Style category
                order='relevance',
                safeSearch='strict'
            ).execute()

            if search_response.get('items'):
                video_id = search_response['items'][0]['id']['videoId']
                video_title = search_response['items'][0]['snippet']['title']
                thumbnail_url = search_response['items'][0]['snippet']['thumbnails']['high']['url']
                channel_title = search_response['items'][0]['snippet']['channelTitle']
                
                # Get video details including duration and statistics
                video_response = youtube.videos().list(
                    part='contentDetails,statistics',
                    id=video_id
                ).execute()
                
                if video_response.get('items'):
                    stats = video_response['items'][0]['statistics']
                    views = int(stats.get('viewCount', 0))
                    likes = int(stats.get('likeCount', 0))
                    
                    # Return video information
                    video_url = f"https://www.youtube.com/watch?v={video_id}"
                    return video_url, video_title, thumbnail_url, channel_title, views, likes
                
                # Fallback if detailed stats aren't available
                video_url = f"https://www.youtube.com/watch?v={video_id}"
                return video_url, video_title, thumbnail_url, channel_title, 0, 0
            
        except Exception as e:
            if "quota" in str(e).lower():
                # Set the quota exceeded flag in session state
                st.session_state.youtube_quota_exceeded = True
                
                # Create a direct search URL as fallback
                encoded_query = urllib.parse.quote(f"how to make {recipe_name} recipe cooking tutorial")
                search_url = f"https://www.youtube.com/results?search_query={encoded_query}&sp=CAASBAgFEAE%253D"
                return search_url, "Find Recipe Video", None, "YouTube", 0, 0
            else:
                st.error(f"Error fetching video: {str(e)}")
                return None, None, None, None, 0, 0
                
        return None, None, None, None, 0, 0
        
    except Exception as e:
        st.error(f"Could not fetch YouTube video: {str(e)}")
        return None, None, None, None, 0, 0

def get_missing_ingredients(available_ingredients, recipe_ingredients):
    """Find missing ingredients from recipe, only using the main ingredient name (ignoring preparation instructions)"""
    def extract_main_ingredient(ingredient):
        main = re.split(r'[,(]', ingredient)[0].strip().lower()
        return main

    def is_real_ingredient(ingredient):
        cleaned = clean_ingredient(ingredient)
        # Filter out empty or known non-ingredient phrases
        if not cleaned:
            return False
        # Add more phrases for preparation instructions
        non_ingredients = [
            'cut into', 'finely chopped', 'peeled and grated', 'crushed','peeled' ,'sliced','cups','crumbled' ,'diced', 'minced', 'to taste', 'optional', 'needed',
            'halved lengthwise', 'halved', 'quartered', 'lengthwise', 'chopped', 'grated', 'shredded', 'rinsed', 'drained', 'divided',
            'thinly', 'thickly', 'beaten', 'softened', 'melted', 'at room temperature', 'for garnish', 'for serving', 'as needed', 'zested', 'seeded', 'pitted', 'cored', 'trimmed', 'cubed', 'julienned', 'smashed', 'mashed', 'rinsed and drained', 'well rinsed', 'well drained', 'with skin', 'without skin', 'with seeds', 'without seeds', 'with peel', 'without peel', 'with shell', 'without shell', 'with bone', 'without bone', 'with fat', 'without fat', 'with liquid', 'without liquid', 'with syrup', 'without syrup', 'with oil', 'without oil', 'with water', 'without water', 'with juice', 'without juice', 'with pulp', 'without pulp', 'with sugar', 'without sugar', 'with salt', 'without salt', 'with pepper', 'without pepper', 'with spice', 'without spice', 'with herbs', 'without herbs', 'with cheese', 'without cheese', 'with cream', 'without cream', 'with milk', 'without milk', 'with butter', 'without butter', 'with flour', 'without flour', 'with egg', 'without egg', 'with yolk', 'without yolk', 'with white', 'without white', 'with shell', 'without shell', 'with bone', 'without bone', 'with fat', 'without fat', 'with skin', 'without skin', 'with seeds', 'without seeds', 'with peel', 'without peel', 'with core', 'without core', 'with pit', 'without pit', 'with rind', 'without rind', 'with zest', 'without zest', 'with stem', 'without stem', 'with stalk', 'without stalk', 'with root', 'without root', 'with tip', 'without tip', 'with leaf', 'without leaf', 'with pod', 'without pod', 'with husk', 'without husk', 'with shell', 'without shell', 'with bone', 'without bone', 'with fat', 'without fat', 'with skin', 'without skin', 'with seeds', 'without seeds', 'with peel', 'without peel', 'with core', 'without core', 'with pit', 'without pit', 'with rind', 'without rind', 'with zest', 'without zest', 'with stem', 'without stem', 'with stalk', 'without stalk', 'with root', 'without root', 'with tip', 'without tip', 'with leaf', 'without leaf', 'with pod', 'without pod', 'with husk', 'without husk'
        ]
        for phrase in non_ingredients:
            if phrase in ingredient or phrase in cleaned:
                return False
        return True

    available = [extract_main_ingredient(ing) for ing in available_ingredients.split(',')]
    recipe = [extract_main_ingredient(ing) for ing in recipe_ingredients.split(',')]

    missing = []
    for ingredient, original in zip(recipe_ingredients.split(','), recipe):
        main_ing = extract_main_ingredient(ingredient)
        if main_ing and not any(avail in main_ing for avail in available):
            if is_real_ingredient(main_ing):
                missing.append(main_ing)
    return list(dict.fromkeys(missing))  # Remove duplicates, preserve order

def create_blinkit_link(ingredient):
    """Create shopping link for missing ingredients"""
    base_url = "https://blinkit.com/s/?q="
    return f"{base_url}{urllib.parse.quote(ingredient)}"

def clean_ingredient(ingredient):
    """Clean ingredient text to improve USDA API matching"""
    # Remove common cooking terms and measurements
    terms_to_remove = [
        'cup', 'cups', 'tablespoon', 'tablespoons', 'tbsp', 'teaspoon', 'teaspoons', 'tsp',
        'pound', 'pounds', 'lb', 'ounce', 'ounces', 'oz', 'gram', 'grams', 'g',
        'chopped', 'diced', 'minced', 'sliced', 'fresh', 'dried', 'cooked',
        'large', 'medium', 'small', 'to taste', 'optional', 'needed'
    ]
    
    cleaned = ingredient.lower()
    for term in terms_to_remove:
        cleaned = cleaned.replace(term, '').strip()
    
    # Remove numbers and special characters
    cleaned = ''.join([c for c in cleaned if not c.isdigit()]).strip()
    cleaned = cleaned.strip('.,/\\()[]{}*+-=!@#$%^&;:\'\"')
    
    return cleaned.strip()

def get_nutritional_info(ingredients):
    """Get nutritional information for ingredients"""
    try:
        nutrition = {
            'calories': 0, 'protein': 0, 'fat': 0, 'carbs': 0,
            'fiber': 0, 'sugar': 0, 'sodium': 0, 'calcium': 0,
            'iron': 0, 'vitamin_c': 0, 'vitamin_a': 0
        }
        
        # Split and clean ingredients
        ingredient_list = [clean_ingredient(ing.strip()) for ing in ingredients.split(',')]
        valid_ingredients = 0
        
        # USDA nutrient mapping with common variations
        nutrient_mapping = {
            'calories': ['energy', 'kcal', 'calories'],
            'protein': ['protein'],
            'fat': ['total lipids', 'fat', 'total fat'],
            'carbs': ['carbohydrate', 'carbohydrates', 'total carbohydrate'],
            'fiber': ['fiber', 'dietary fiber', 'total dietary fiber'],
            'sugar': ['sugars', 'total sugars', 'sugar total'],
            'sodium': ['sodium', 'na'],
            'calcium': ['calcium', 'ca'],
            'iron': ['iron', 'fe'],
            'vitamin_c': ['vitamin c', 'ascorbic acid', 'total ascorbic acid'],
            'vitamin_a': ['vitamin a', 'retinol', 'vitamin a, rae']
        }
        
        for ingredient in ingredient_list:
            if not ingredient:  # Skip empty ingredients
                continue
                
            try:
                # Search for the ingredient
                search_url = f"https://api.nal.usda.gov/fdc/v1/foods/search?api_key={USDA_API_KEY}&query={ingredient}&pageSize=1&dataType=SR%20Legacy,Foundation,Survey%20(FNDDS)"
                response = requests.get(search_url)
                
                if response.status_code == 200:
                    data = response.json()
                    if data.get('foods') and len(data['foods']) > 0:
                        food = data['foods'][0]
                        nutrients = food.get('foodNutrients', [])
                        found_nutrients = False
                        
                        for nutrient in nutrients:
                            name = nutrient.get('nutrientName', '').lower()
                            value = nutrient.get('value', 0)
                            
                            if value is None or value == 0:
                                continue
                                
                            # Check each nutrient type
                            for nutrient_key, possible_names in nutrient_mapping.items():
                                if any(possible_name in name.lower() for possible_name in possible_names):
                                    nutrition[nutrient_key] += float(value)
                                    found_nutrients = True
                                    break
                        
                        if found_nutrients:
                            valid_ingredients += 1
            
            except Exception as e:
                continue
        
        # Calculate average values if we found any valid ingredients
        if valid_ingredients > 0:
            for nutrient in nutrition:
                nutrition[nutrient] = round(nutrition[nutrient] / valid_ingredients, 1)
                
            # Ensure we have some meaningful values
            has_values = any(value > 0 for value in nutrition.values())
            if not has_values:
                return None, None
        else:
            return None, None
        
        # Calculate daily value percentages
        daily_values = {}
        for nutrient, value in nutrition.items():
            if nutrient in DAILY_VALUES and DAILY_VALUES[nutrient] > 0:
                percentage = (value / DAILY_VALUES[nutrient]) * 100
                daily_values[nutrient] = round(min(100, percentage), 1)
        
        return nutrition, daily_values
    
    except Exception as e:
        return None, None

def is_available_on_blinkit(ingredient):
    """Check if ingredient is available on Blinkit, using cache."""
    key = ingredient.strip().lower()
    if key in blinkit_cache:
        return blinkit_cache[key]
    # Query Blinkit search page
    url = f"https://www.blinkit.com/s/?q={requests.utils.quote(ingredient)}"
    try:
        resp = requests.get(url, timeout=5)
        # Blinkit returns 'Nothing here yet' if not found
        found = 'Nothing here yet' not in resp.text and 'Request a product' not in resp.text
    except Exception:
        found = False
    blinkit_cache[key] = found
    with open(BLINKIT_CACHE_FILE, 'w') as f:
        json.dump(blinkit_cache, f)
    return found

def display_recipes(matching_recipes, user_ingredients):
    """Display recipe cards with all information"""
    if not matching_recipes.empty:
        st.markdown("""
            <div style="text-align: center; margin-bottom: 2rem;">
                <h2>Top 5 Most Relevant Recipes</h2>
                <p>Based on your available ingredients</p>
            </div>
        """, unsafe_allow_html=True)
    
    def extract_main_ingredient(ingredient):
        return re.split(r"[,(]", ingredient)[0].strip().lower()

    for _, recipe in matching_recipes.iterrows():
        # Recipe Card
        st.markdown(f"""
            <div class="recipe-card">
                <h2>{recipe['Title']}</h2>
                <p><strong>Ingredients:</strong> {recipe['Ingredients']}</p>
                <p><strong>Instructions:</strong> {recipe['Instructions']}</p>
            </div>
        """, unsafe_allow_html=True)
        
        # Missing Ingredients
        missing = get_missing_ingredients(user_ingredients, recipe['Ingredients'])
        if missing:
            st.markdown("""
                <div class="missing-ingredients">
                    <h3>Missing Ingredients</h3>
            """, unsafe_allow_html=True)
            
            for ingredient in missing:
                main_ing = extract_main_ingredient(ingredient)
                if is_available_on_blinkit(main_ing):
                    blinkit_link = create_blinkit_link(main_ing)
                    st.markdown(f"""
                        <div style="display: flex; align-items: center; gap: 1rem; margin: 10px 0;">
                            <span style="flex: 1;">• {main_ing}</span>
                            <a href="{blinkit_link}" target="_blank" class="blinkit-button" style="white-space: nowrap;">
                                <img src="{BLINKIT_ICON_URL}" class="blinkit-icon">
                                Buy on Blinkit
                            </a>
                        </div>
                    """, unsafe_allow_html=True)
                else:
                    st.markdown(f"<div style='margin: 10px 0;'>• {main_ing} <span style='color: #888;'>(Not available on Blinkit)</span></div>", unsafe_allow_html=True)
            
            st.markdown("</div>", unsafe_allow_html=True)
        
        # Nutritional Information
        nutrition, daily_values = get_nutritional_info(recipe['Ingredients'])
        if nutrition and daily_values:
            st.markdown("""
                <div class="recipe-card">
                    <h3>Nutritional Information (per 100g)</h3>
                </div>
            """, unsafe_allow_html=True)
            
            # Create nutrition table data
            nutrition_data = []
            for nutrient, value in nutrition.items():
                if value > 0:  # Only show nutrients with values
                    unit = 'kcal' if nutrient == 'calories' else 'g' if nutrient in ['protein', 'fat', 'carbs', 'fiber', 'sugar'] else 'mg'
                    daily_value = daily_values.get(nutrient, 0)
                    nutrition_data.append({
                        "Nutrient": nutrient.replace('_', ' ').title(),
                        "Amount": f"{value:.1f} {unit}",
                        "% Daily Value": f"{daily_value:.1f}%"
                    })
            
            if nutrition_data:
                nutrition_df = pd.DataFrame(nutrition_data)
                st.dataframe(
                    nutrition_df,
                    hide_index=True,
                    column_config={
                        "Nutrient": st.column_config.TextColumn("Nutrient", width="medium"),
                        "Amount": st.column_config.TextColumn("Amount", width="medium"),
                        "% Daily Value": st.column_config.TextColumn("% Daily Value", width="medium")
                    }
                )
            else:
                st.info("No nutritional information available for this recipe.")
        else:
            st.info("No nutritional information available for this recipe.")
        
        # YouTube Video
        video_url, video_title, thumbnail_url, channel_title, views, likes = get_youtube_video(recipe['Title'])
        if video_url:
            st.markdown("""
                <div class="video-card">
                    <h3>Video Tutorial</h3>
                </div>
            """, unsafe_allow_html=True)
            
            if thumbnail_url:
                col1, col2 = st.columns([1, 2])
                with col1:
                    st.image(thumbnail_url, use_container_width=True)
                
                with col2:
                    st.markdown(f"""
                        <div style="height: 100%; display: flex; flex-direction: column; justify-content: space-between;">
                            <div>
                                <p style="font-size: 1.1rem; font-weight: 500; margin-bottom: 8px;">{video_title}</p>
                                <p style="color: #666; margin-bottom: 8px;">By {channel_title}</p>
                                {f'<p style="color: #666; font-size: 0.9rem;">{format(views, ",")} views • {format(likes, ",")} likes</p>' if views > 0 else ''}
                            </div>
                            <a href="{video_url}" target="_blank" class="blinkit-button" style="width: fit-content; margin-top: 1rem;">
                                {thumbnail_url and "Watch Video Tutorial" or "Find Recipe Video on YouTube"}
                            </a>
                        </div>
                    """, unsafe_allow_html=True)
            else:
                st.markdown(f"""
                    <div style="text-align: center; padding: 1rem;">
                        <p style="margin-bottom: 1rem;">Find a video tutorial for this recipe on YouTube</p>
                        <a href="{video_url}" target="_blank" class="blinkit-button">
                            Find Recipe Video on YouTube
                        </a>
                    </div>
                """, unsafe_allow_html=True)
        
        st.markdown("<hr style='margin: 30px 0;'>", unsafe_allow_html=True)

# Navigation
def render_navigation():
    # Don't show navigation on login page
    if st.session_state.page == "login":
        return
        
    col1, col2 = st.columns([2, 3])
    with col1:
        st.markdown('<div class="nav-title">Smart Recipe Suggestions</div>', unsafe_allow_html=True)
    
    with col2:
        if st.session_state.logged_in:
            cols = st.columns(4)
            with cols[0]:
                if st.button("🏠 Home", use_container_width=True, key="nav_home"):
                    st.session_state.page = "home"
                    st.rerun()
            with cols[1]:
                if st.button("ℹ️ About", use_container_width=True, key="nav_about"):
                    st.session_state.page = "about"
                    st.rerun()
            with cols[2]:
                if st.button("📞 Contact", use_container_width=True, key="nav_contact"):
                    st.session_state.page = "contact"
                    st.rerun()
            with cols[3]:
                if st.button("🚪 Logout", use_container_width=True, key="nav_logout"):
                    st.session_state.logged_in = False
                    st.session_state.current_user = None
                    st.session_state.page = "login"
                    st.rerun()
        else:
            cols = st.columns(2)
            with cols[0]:
                if st.button("🔑 Login", use_container_width=True, key="nav_login"):
                    st.session_state.page = "login"
                    st.rerun()
            with cols[1]:
                if st.button("📝 Sign Up", use_container_width=True, key="nav_signup"):
                    st.session_state.page = "signup"
                    st.rerun()

# Page Components
def render_home_page():
    st.title("🍳 Welcome to Smart Recipe Suggestions")
    st.markdown("### Find recipes based on your ingredients")

    # Show recent searches for the logged-in user
    username = st.session_state.current_user
    if username and username in search_history and search_history[username]:
        st.markdown("#### Your Recent Searches")
        for i, entry in enumerate(reversed(search_history[username]), 1):
            st.markdown(f"{i}. {entry}")

    ingredients = st.text_area(
        "Enter your ingredients (comma-separated):",
        placeholder="e.g., chicken, rice, tomatoes",
        help="Enter the ingredients you have, separated by commas"
    )
    
    if st.button("Find Recipes", type="primary"):
        if ingredients:
            add_to_search_history(username, ingredients)
            results = search_recipes(ingredients)
            if not results.empty:
                st.success(f"Found {len(results)} matching recipes!")
                display_recipes(results, ingredients)
            else:
                st.warning("No recipes found with those ingredients. Try different combinations!")
        else:
            st.warning("Please enter some ingredients to search for recipes.")

def render_signup_page():
    st.markdown("""
        <div class="signup-container">
            <h2>Create Your Account</h2>
            <p>Join us to discover amazing recipes!</p>
        </div>
    """, unsafe_allow_html=True)
    
    with st.form("signup_form"):
        username = st.text_input("Username")
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        confirm_password = st.text_input("Confirm Password", type="password")
        submit = st.form_submit_button("Sign Up")
        
        if submit:
            if not username or not email or not password:
                st.error("Please fill in all fields")
            elif password != confirm_password:
                st.error("Passwords do not match")
            else:
                # Read the current users file
                if os.path.exists(USERS_FILE):
                    current_users_df = pd.read_csv(USERS_FILE)
                else:
                    current_users_df = pd.DataFrame(columns=['username', 'password', 'email'])
                
                # Check if username exists
                if username in current_users_df['username'].values:
                    st.error("Username already exists")
                else:
                    # Add new user to the dataframe
                    new_user = pd.DataFrame({
                        'username': [username],
                        'password': [password],  # In a real app, you should hash the password
                        'email': [email]
                    })
                    updated_users_df = pd.concat([current_users_df, new_user], ignore_index=True)
                    updated_users_df.to_csv(USERS_FILE, index=False)
                    st.success("Account created successfully! Please login.")
                    st.session_state.page = "login"
                    st.rerun()
    
    st.markdown("""
        <div style="text-align: center; margin-top: 1rem;">
            <p>Already have an account? <a href="?page=login">Login</a></p>
        </div>
    """, unsafe_allow_html=True)

def render_login_page():
    # Welcome back container at the top
    st.markdown("""
        <style>
            .welcome-container {
                background-color: white;
                padding: 1.5rem;
                border-radius: 12px;
                text-align: center;
                margin-bottom: 2rem;
                box-shadow: 0 2px 4px rgba(0,0,0,0.05);
            }
            .welcome-text {
                font-size: 2rem;
                font-weight: 600;
                color: var(--mint-dark);
                margin-bottom: 0.5rem;
            }
            .welcome-subtext {
                font-size: 1.1rem;
                color: #666666;
            }
            .login-form {
                background-color: transparent;
                padding: 1rem 0;
            }
            /* Add styling for the form container */
            .stForm {
                background-color: white !important;
                padding: 2rem !important;
                border-radius: 12px !important;
                box-shadow: 0 2px 10px rgba(0,0,0,0.08) !important;
                margin-bottom: 0 !important;
            }
            /* Style form inputs */
            .stTextInput > div > div > input {
                border: 1px solid #e0e0e0 !important;
                border-radius: 8px !important;
                padding: 0.5rem 1rem !important;
                font-size: 1rem !important;
            }
            .stTextInput > div > div > input:focus {
                border-color: var(--mint-medium) !important;
                box-shadow: 0 0 0 2px rgba(127, 207, 186, 0.2) !important;
            }
            .stButton > button {
                background-color: var(--mint-medium);
                color: white;
                padding: 0.75rem 0;
                border-radius: 8px;
                font-weight: 500;
                font-size: 1.1rem;
                transition: all 0.3s ease;
                width: 100%;
                border: none;
                margin-top: 0.5rem;
            }
            .stButton > button:hover {
                background-color: var(--mint-dark);
                transform: translateY(-1px);
            }
            .create-account-section {
                background-color: white;
                padding: 1.5rem;
                border-radius: 0 0 12px 12px;
                text-align: center;
                border-top: 1px solid #f0f0f0;
                box-shadow: 0 2px 10px rgba(0,0,0,0.08);
            }
            .create-account-text {
                color: #666666;
                margin-bottom: 0.5rem;
            }
            .create-account-link {
                color: var(--mint-medium);
                text-decoration: none;
                font-weight: 500;
            }
            .create-account-link:hover {
                text-decoration: underline;
            }
            /* Add label styling */
            .stTextInput > label {
                color: #333333 !important;
                font-weight: 500 !important;
                font-size: 1rem !important;
                margin-bottom: 0.5rem !important;
            }
            /* Container for form and create account section */
            .form-container {
                margin-bottom: 1rem;
            }
        </style>
        <div class="welcome-container">
            <div class="welcome-text">Welcome Back! 👋</div>
            <div class="welcome-subtext">We're excited to help you discover delicious recipes today!</div>
        </div>
    """, unsafe_allow_html=True)

    # Create two columns for layout
    col1, col2 = st.columns([1, 1])
    
    with col1:
        st.markdown('<div class="form-container">', unsafe_allow_html=True)
        with st.form("login_form", clear_on_submit=False):
            st.text_input("Username", key="username", placeholder="Enter your username")
            st.text_input("Password", type="password", key="password", placeholder="Enter your password")
            submit = st.form_submit_button("Start Cooking")
            
            if submit:
                username = st.session_state.username
                password = st.session_state.password
                
                if os.path.exists(USERS_FILE):
                    current_users_df = pd.read_csv(USERS_FILE)
                    user = current_users_df[(current_users_df['username'] == username) & 
                                          (current_users_df['password'] == password)]
                    if not user.empty:
                        st.session_state.logged_in = True
                        st.session_state.current_user = username
                        st.session_state.page = "home"
                        st.rerun()
                    else:
                        st.error("Invalid credentials")
                else:
                    st.error("No registered users found. Please sign up first.")

        st.markdown("""
            <div class="create-account-section">
                <div class="create-account-text">
                    Don't have an account? <a href="?page=signup" class="create-account-link">Create one</a>
                </div>
                <div class="create-account-text">
                    Discover recipes based on ingredients you have!
                </div>
            </div>
            </div>
        """, unsafe_allow_html=True)

    # Right column with image
    with col2:
        st.markdown("""
            <div style="background: linear-gradient(rgba(0,0,0,0.3), rgba(0,0,0,0.3)), url('https://images.unsplash.com/photo-1498837167922-ddd27525d352?ixlib=rb-4.0.3&ixid=MnwxMjA3fDB8MHxwaG90by1wYWdlfHx8fGVufDB8fHx8&auto=format&fit=crop&w=2340&q=80');
                      height: 500px;
                      border-radius: 12px;
                      background-size: cover;
                      background-position: center;
                      display: flex;
                      flex-direction: column;
                      justify-content: center;
                      align-items: center;
                      margin-top: 0;
                      padding: 2rem;
                      color: white;
                      text-align: center;">
                <h2 style="font-size: 2rem; margin-bottom: 1rem; color: white;">Discover Amazing Recipes</h2>
                <p style="font-size: 1.1rem; color: white;">Transform your ingredients into delicious meals with personalized recipe recommendations</p>
            </div>
        """, unsafe_allow_html=True)

def render_about_page():
    st.title("About Us")
    
    st.markdown("""
    Smart Recipe Suggestions is your ultimate kitchen companion, helping you discover delicious recipes based on the ingredients 
    you already have. Our mission is to reduce food waste and make cooking more accessible and enjoyable for everyone.
    """)
    
    st.header("Our Features")
    
    # Feature cards with icons
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### 🔍 Smart Recipe Search")
        st.markdown("Get personalized recipe recommendations based on the ingredients available in your kitchen.")
        
        st.markdown("### 📊 Nutritional Information")
        st.markdown("Access detailed nutritional information for healthy meal planning and dietary tracking.")
        
    with col2:
        st.markdown("### 🛒 Easy Shopping Integration")
        st.markdown("Seamlessly order missing ingredients through Blinkit integration for a convenient cooking experience.")
        
        st.markdown("### 🎥 Video Tutorials")
        st.markdown("Watch step-by-step video tutorials to guide you through the cooking process.")
    
    # Additional information
    st.header("Why Choose Smart Recipe Suggestions?")
    st.markdown("""
    - **Reduce Food Waste**: Make the most of ingredients you already have
    - **Save Time**: Quick and easy recipe search based on available ingredients
    - **Eat Healthy**: Access nutritional information for better meal planning
    - **Learn Cooking**: Follow video tutorials for perfect results
    - **Shop Smart**: Order missing ingredients with just one click
    """)
    
    # Contact information
    st.header("Get in Touch")
    st.markdown("""
    Have questions or suggestions? We'd love to hear from you!
    
    📧 Email us at: [smartrecipesuggestions11@gmail.com](mailto:smartrecipesuggestions11@gmail.com)
    """)
    
    # Add some spacing at the bottom
    st.markdown("<br>", unsafe_allow_html=True)

def render_contact_page():
    st.title("Contact Us")
    st.markdown("### Have questions or suggestions? We'd love to hear from you!")

    # Email Section
    st.markdown("---")
    st.subheader("📧 Email Us")
    st.markdown("[smartrecipesuggestions11@gmail.com](mailto:smartrecipesuggestions11@gmail.com)")
    
    # Contact Form Section
    st.markdown("---")
    st.subheader("📝 Send us a Message")
    
    with st.form("contact_form", clear_on_submit=True):
        name = st.text_input("Name", placeholder="Enter your name")
        email = st.text_input("Email", placeholder="Enter your email")
        message = st.text_area("Message", placeholder="Type your message here", height=150)
        
        col1, col2, col3 = st.columns([1, 1, 1])
        with col2:
            submit_button = st.form_submit_button("Send Message", use_container_width=True)
        
        if submit_button:
            if name and email and message:
                st.success("Thank you for your message! We'll get back to you soon.")
                # Here you could add code to actually send the email or store the message
            else:
                st.error("Please fill in all fields.")

    # Add some styling
    st.markdown("""
    <style>
        .stForm > div > div > div > div > div > label {
            font-size: 1.1rem;
            font-weight: 500;
            color: #333;
        }
        .stTextInput > div > div > input,
        .stTextArea > div > div > textarea {
            background-color: white;
            padding: 10px;
            font-size: 1rem;
            border: 1px solid #ddd;
            border-radius: 8px;
        }
        .stTextInput > div > div > input:focus,
        .stTextArea > div > div > textarea:focus {
            border-color: #7fcfba;
            box-shadow: 0 0 0 2px rgba(127, 207, 186, 0.2);
        }
    </style>
    """, unsafe_allow_html=True)

# Main App Logic
render_navigation()

# Main page routing
if st.session_state.page == "logout":
    st.session_state.logged_in = False
    st.session_state.current_user = None
    st.session_state.page = "login"
    st.rerun()
elif not st.session_state.logged_in and st.session_state.page not in ["login", "signup"]:
    st.session_state.page = "login"
    st.rerun()
elif st.session_state.page == "login":
    render_login_page()
elif st.session_state.page == "signup":
    render_signup_page()
elif st.session_state.page == "home" and st.session_state.logged_in:
    render_home_page()
elif st.session_state.page == "about":
    render_about_page()
elif st.session_state.page == "contact":
    render_contact_page()
else:
    st.session_state.page = "home"
    st.rerun()
