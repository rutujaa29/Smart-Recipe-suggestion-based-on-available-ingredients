import streamlit as st
import pandas as pd
import os
import spacy

# Set page title
st.set_page_config(
    page_title="Recipe Finder",
    layout="wide",
    page_icon="🍳"
)

# Initialize session state
if "page" not in st.session_state:
    st.session_state.page = "home"
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

# Main navigation
if st.session_state.page == "home":
    st.title("Welcome to Recipe Finder")
    
    if st.button("Login"):
        st.session_state.page = "login"
    if st.button("Sign Up"):
        st.session_state.page = "signup"

elif st.session_state.page == "login":
    st.title("Login")
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    
    if st.button("Log in"):
        st.session_state.logged_in = True
        st.session_state.page = "search"
        st.success("Login successful!")
    
    if st.button("Back to Home"):
        st.session_state.page = "home"

elif st.session_state.page == "signup":
    st.title("Sign Up")
    username = st.text_input("Username")
    email = st.text_input("Email")
    password = st.text_input("Password", type="password")
    
    if st.button("Create Account"):
        st.success("Account created!")
        st.session_state.page = "login"
    
    if st.button("Back to Home"):
        st.session_state.page = "home"

elif st.session_state.page == "search":
    if not st.session_state.logged_in:
        st.warning("Please log in first")
        st.session_state.page = "login"
    else:
        st.title("Search Recipes")
        ingredients = st.text_input("Enter ingredients (comma-separated)")
        
        if st.button("Search"):
            st.write("Searching for recipes...")
        
        if st.button("Logout"):
            st.session_state.logged_in = False
            st.session_state.page = "home"
            st.rerun() 