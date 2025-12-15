import streamlit as st
import requests
import json
import time
from datetime import datetime, timedelta
from typing import List, Dict, Any
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import random
import os
from dotenv import load_dotenv

load_dotenv()

# Configuration
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
THEMES = {
    "light": {
        "primary": "#10a37f",
        "background": "#ffffff",
        "secondary": "#f7f7f8",
        "text": "#000000",
        "border": "#e5e5e5"
    },
    "dark": {
        "primary": "#10a37f",
        "background": "#343541",
        "secondary": "#444654",
        "text": "#ffffff",
        "border": "#565869"
    }
}

# Initialize session state
def init_session_state():
    defaults = {
        "token": None,
        "user": None,
        "current_session": None,
        "chat_history": [],
        "sessions": [],
        "theme": "light",
        "sidebar_collapsed": False,
        "api_status": None,
        "model": "gpt-3.5-turbo",
        "temperature": 0.7,
        "streaming": True,
        "messages": {}
    }
    
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

init_session_state()

# Page configuration
st.set_page_config(
    page_title="🤖 ChatGPT Clone Pro",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "Get Help": "https://github.com/yourusername/chatgpt-clone",
        "Report a bug": "https://github.com/yourusername/chatgpt-clone/issues",
        "About": "A professional ChatGPT clone with advanced features"
    }
)

# Custom CSS
def apply_custom_css(theme):
    theme_colors = THEMES[theme]
    
    css = f"""
    <style>
    /* Global Styles */
    .stApp {{
        background-color: {theme_colors['background']};
    }}
    
    /* Sidebar */
    section[data-testid="stSidebar"] {{
        background-color: {theme_colors['secondary']} !important;
    }}
    
    /* Chat Messages */
    .chat-message {{
        padding: 1.5rem;
        border-radius: 0.75rem;
        margin-bottom: 1rem;
        max-width: 85%;
        line-height: 1.6;
    }}
    
    .user-message {{
        background-color: {theme_colors['primary']}15;
        border-left: 4px solid {theme_colors['primary']};
        margin-left: auto;
        margin-right: 0;
    }}
    
    .assistant-message {{
        background-color: {theme_colors['secondary']};
        border-left: 4px solid #8e8ea0;
        margin-left: 0;
        margin-right: auto;
    }}
    
    .message-header {{
        display: flex;
        align-items: center;
        margin-bottom: 0.5rem;
        font-weight: 600;
        color: {theme_colors['text']};
    }}
    
    .message-time {{
        font-size: 0.8rem;
        color: #6b7280;
        margin-left: auto;
    }}
    
    .message-content {{
        color: {theme_colors['text']};
    }}
    
    /* Buttons */
    .stButton > button {{
        border-radius: 0.5rem;
        padding: 0.5rem 1rem;
        font-weight: 500;
        transition: all 0.2s;
    }}
    
    .stButton > button:hover {{
        transform: translateY(-1px);
        box-shadow: 0 4px 12px rgba(0,0,0,0.1);
    }}
    
    /* Input */
    .stTextInput > div > div > input {{
        border-radius: 0.5rem;
        border: 1px solid {theme_colors['border']};
        padding: 0.75rem;
    }}
    
    /* Cards */
    .session-card {{
        padding: 1rem;
        border-radius: 0.75rem;
        border: 1px solid {theme_colors['border']};
        margin-bottom: 0.5rem;
        cursor: pointer;
        transition: all 0.2s;
    }}
    
    .session-card:hover {{
        border-color: {theme_colors['primary']};
        transform: translateX(4px);
    }}
    
    .session-card.active {{
        border-color: {theme_colors['primary']};
        background-color: {theme_colors['primary']}10;
    }}
    
    /* Weather Card */
    .weather-card {{
        padding: 1.5rem;
        border-radius: 1rem;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        margin: 1rem 0;
    }}
    
    /* Status Indicators */
    .status-indicator {{
        display: inline-block;
        width: 8px;
        height: 8px;
        border-radius: 50%;
        margin-right: 6px;
    }}
    
    .status-online {{ background-color: #10a37f; }}
    .status-offline {{ background-color: #ef4444; }}
    .status-warning {{ background-color: #f59e0b; }}
    
    /* Scrollbar */
    ::-webkit-scrollbar {{
        width: 8px;
    }}
    
    ::-webkit-scrollbar-track {{
        background: {theme_colors['secondary']};
    }}
    
    ::-webkit-scrollbar-thumb {{
        background: {theme_colors['border']};
        border-radius: 4px;
    }}
    
    ::-webkit-scrollbar-thumb:hover {{
        background: {theme_colors['primary']};
    }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)

# API Functions
def check_api_status():
    try:
        response = requests.get(f"{API_BASE_URL}/api/health", timeout=3)
        return response.status_code == 200
    except:
        return False

def login(username, password):
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/auth/login",
            data={"username": username, "password": password}
        )
        if response.status_code == 200:
            token_data = response.json()
            st.session_state.token = token_data["access_token"]
            
            headers = {"Authorization": f"Bearer {st.session_state.token}"}
            user_response = requests.get(
                f"{API_BASE_URL}/api/auth/me",
                headers=headers
            )
            if user_response.status_code == 200:
                st.session_state.user = user_response.json()
                return True, "Login successful!"
        return False, "Invalid credentials"
    except Exception as e:
        return False, f"Connection error: {str(e)}"

def register(username, email, password, confirm_password):
    if password != confirm_password:
        return False, "Passwords don't match"
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/auth/register",
            json={
                "username": username,
                "email": email,
                "password": password,
                "confirm_password": confirm_password
            }
        )
        if response.status_code == 200:
            return True, "Registration successful! Please login."
        else:
            error = response.json().get("detail", "Registration failed")
            return False, error
    except Exception as e:
        return False, f"Connection error: {str(e)}"

def create_session(topic, title=None, model="gpt-3.5-turbo"):
    headers = {"Authorization": f"Bearer {st.session_state.token}"}
    data = {
        "topic": topic,
        "model_used": model,
        "settings": {
            "temperature": st.session_state.temperature,
            "streaming": st.session_state.streaming
        }
    }
    if title:
        data["title"] = title
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/chat/sessions",
            headers=headers,
            json=data
        )
        if response.status_code == 200:
            return response.json()
    except Exception as e:
        st.error(f"Error: {str(e)}")
    return None

def send_message(message, session_id, stream=True):
    headers = {
        "Authorization": f"Bearer {st.session_state.token}",
        "Content-Type": "application/json"
    }
    data = {
        "message": message,
        "session_id": session_id,
        "stream": stream,
        "temperature": st.session_state.temperature
    }
    
    try:
        if stream:
            response = requests.post(
                f"{API_BASE_URL}/api/chat/message",
                headers=headers,
                json=data,
                stream=True
            )
            return response
        else:
            response = requests.post(
                f"{API_BASE_URL}/api/chat/message",
                headers=headers,
                json=data
            )
            if response.status_code == 200:
                return response.json()
    except Exception as e:
        st.error(f"Error: {str(e)}")
    return None

def load_sessions():
    headers = {"Authorization": f"Bearer {st.session_state.token}"}
    try:
        response = requests.get(
            f"{API_BASE_URL}/api/chat/sessions",
            headers=headers
        )
        if response.status_code == 200:
            st.session_state.sessions = response.json()
    except Exception as e:
        st.error(f"Error: {str(e)}")

def load_chat_history(session_id):
    headers = {"Authorization": f"Bearer {st.session_state.token}"}
    try:
        response = requests.get(
            f"{API_BASE_URL}/api/chat/sessions/{session_id}/messages?limit=100",
            headers=headers
        )
        if response.status_code == 200:
            st.session_state.chat_history = response.json()
            # Store in messages dict for quick access
            st.session_state.messages[session_id] = response.json()
    except Exception as e:
        st.error(f"Error: {str(e)}")

def get_system_status():
    try:
        response = requests.get(f"{API_BASE_URL}/api/system/status", timeout=3)
        if response.status_code == 200:
            return response.json()
    except:
        return None

# UI Components
def render_sidebar():
    with st.sidebar:
        # Logo and Title
        st.markdown("""
        <div style="text-align: center; margin-bottom: 2rem;">
            <h1 style="color: #10a37f; margin-bottom: 0.5rem;">🤖 ChatGPT Pro</h1>
            <p style="color: #6b7280; font-size: 0.9rem;">Advanced AI Assistant</p>
        </div>
        """, unsafe_allow_html=True)
        
        # Theme Toggle
        col1, col2 = st.columns([1, 1])
        with col1:
            if st.button("🌙" if st.session_state.theme == "light" else "☀️"):
                st.session_state.theme = "dark" if st.session_state.theme == "light" else "light"
                st.rerun()
        
        with col2:
            if st.button("🔄"):
                load_sessions()
                if st.session_state.current_session:
                    load_chat_history(st.session_state.current_session["id"])
                st.rerun()
        
        st.divider()
        
        if not st.session_state.token:
            # Authentication Section
            auth_tab = st.selectbox("Select", ["Login", "Register"])
            
            if auth_tab == "Login":
                st.subheader("🔐 Login")
                login_username = st.text_input("Username", key="login_user")
                login_password = st.text_input("Password", type="password", key="login_pass")
                
                if st.button("Login", type="primary", use_container_width=True):
                    with st.spinner("Authenticating..."):
                        success, message = login(login_username, login_password)
                        if success:
                            st.success(message)
                            time.sleep(1)
                            st.rerun()
                        else:
                            st.error(message)
            
            else:  # Register
                st.subheader("📝 Register")
                reg_username = st.text_input("Username", key="reg_user")
                reg_email = st.text_input("Email", key="reg_email")
                reg_password = st.text_input("Password", type="password", key="reg_pass")
                reg_confirm = st.text_input("Confirm Password", type="password", key="reg_confirm")
                
                if st.button("Create Account", use_container_width=True):
                    if len(reg_password) < 8:
                        st.error("Password must be at least 8 characters")
                    else:
                        with st.spinner("Creating account..."):
                            success, message = register(reg_username, reg_email, reg_password, reg_confirm)
                            if success:
                                st.success(message)
                            else:
                                st.error(message)
        
        else:
            # User Info
            user = st.session_state.user
            st.markdown(f"""
            <div style="display: flex; align-items: center; margin-bottom: 1rem;">
                <div style="background-color: #10a37f; color: white; width: 40px; height: 40px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-weight: bold; margin-right: 12px;">
                    {user['username'][0].upper()}
                </div>
                <div>
                    <div style="font-weight: 600;">{user['username']}</div>
                    <div style="font-size: 0.8rem; color: #6b7280;">{user['email']}</div>
                </div>
            </div>
            """, unsafe_allow_html=True)
            
            # Settings
            with st.expander("⚙️ Settings", expanded=False):
                st.session_state.model = st.selectbox(
                    "AI Model",
                    ["gpt-3.5-turbo", "gpt-4"],
                    index=0
                )
                st.session_state.temperature = st.slider(
                    "Creativity",
                    min_value=0.0,
                    max_value=2.0,
                    value=0.7,
                    help="Higher values make output more creative"
                )
                st.session_state.streaming = st.checkbox(
                    "Stream responses",
                    value=True,
                    help="Show responses as they're generated"
                )
            
            st.divider()
            
            # Sessions List
            st.subheader("📁 Your Chats")
            
            if st.button("➕ New Chat", type="primary", use_container_width=True):
                with st.form("new_chat_form"):
                    topic = st.selectbox(
                        "Topic",
                        ["general", "sport", "science", "history", "business", "technology", "health", "education"],
                        format_func=lambda x: x.capitalize()
                    )
                    title = st.text_input("Chat Title (Optional)")
                    
                    if st.form_submit_button("Start Chat", use_container_width=True):
                        session = create_session(topic, title, st.session_state.model)
                        if session:
                            st.session_state.current_session = session
                            st.session_state.chat_history = []
                            st.rerun()
            
            # Load and display sessions
            if not st.session_state.sessions:
                load_sessions()
            
            for session in st.session_state.sessions:
                is_active = st.session_state.current_session and session["id"] == st.session_state.current_session["id"]
                active_class = "active" if is_active else ""
                
                # Format time
                created_time = datetime.fromisoformat(session['created_at'].replace('Z', '+00:00'))
                time_str = created_time.strftime("%b %d")
                if (datetime.now() - created_time).days == 0:
                    time_str = "Today"
                elif (datetime.now() - created_time).days == 1:
                    time_str = "Yesterday"
                
                emoji_map = {
                    "sport": "⚽",
                    "science": "🔬",
                    "history": "📜",
                    "general": "💬",
                    "business": "💼",
                    "technology": "💻",
                    "health": "🏥",
                    "education": "🎓"
                }
                
                st.markdown(f"""
                <div class="session-card {active_class}" onclick="this.click();">
                    <div style="display: flex; justify-content: space-between; align-items: start;">
                        <div>
                            <div style="font-weight: 600; display: flex; align-items: center; gap: 8px;">
                                {emoji_map.get(session['topic'], '💬')} {session['title']}
                            </div>
                            <div style="font-size: 0.8rem; color: #6b7280; margin-top: 4px;">
                                {session['topic'].capitalize()} • {session['message_count']} messages
                            </div>
                        </div>
                        <div style="font-size: 0.8rem; color: #9ca3af;">{time_str}</div>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                
                # Make the div clickable
                if st.button(f"Select {session['id']}", key=f"btn_{session['id']}", 
                           label_visibility="hidden", use_container_width=True):
                    st.session_state.current_session = session
                    load_chat_history(session["id"])
                    st.rerun()
            
            st.divider()
            
            # System Status
            status_data = get_system_status()
            if status_data:
                st.caption("System Status")
                cols = st.columns(2)
                cols[0].metric("OpenAI", "✅" if status_data["openai"]["status"] == "connected" else "❌")
                cols[1].metric("Memory", f"{status_data['memory']['used_gb']:.1f} GB")
            
            # Logout
            if st.button("🚪 Logout", use_container_width=True):
                st.session_state.token = None
                st.session_state.user = None
                st.session_state.current_session = None
                st.session_state.chat_history = []
                st.session_state.sessions = []
                st.session_state.messages = {}
                st.rerun()

def render_chat_message(message, is_user=True):
    theme_colors = THEMES[st.session_state.theme]
    
    # Format time
    msg_time = datetime.fromisoformat(message['created_at'].replace('Z', '+00:00'))
    time_str = msg_time.strftime("%I:%M %p")
    
    # Determine avatar and name
    if is_user:
        avatar = "👤"
        name = "You"
        message_class = "user-message"
        bg_color = theme_colors['primary'] + "15"
    else:
        avatar = "🤖"
        name = "Assistant"
        message_class = "assistant-message"
        bg_color = theme_colors['secondary']
    
    # Render message
    st.markdown(f"""
    <div class="chat-message {message_class}" style="background-color: {bg_color};">
        <div class="message-header">
            <span style="margin-right: 8px;">{avatar}</span>
            <span>{name}</span>
            <span class="message-time">{time_str}</span>
        </div>
        <div class="message-content">
            {message['response'] if is_user else message.get('response', '')}
        </div>
    </div>
    """, unsafe_allow_html=True)

def render_chat_interface():
    if not st.session_state.current_session:
        # Welcome screen
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            st.markdown("""
            <div style="text-align: center; padding: 4rem 0;">
                <h1 style="color: #10a37f; font-size: 3rem;">🤖</h1>
                <h2>Welcome to ChatGPT Pro</h2>
                <p style="color: #6b7280; margin: 1rem 0 2rem 0;">
                    Select a chat from the sidebar or create a new one to start<br>
                    conversing with your AI assistant.
                </p>
            </div>
            """, unsafe_allow_html=True)
        
        # Feature highlights
        st.markdown("---")
        col1, col2, col3, col4 = st.columns(4)
        
        features = [
            ("⚡ Fast Responses", "Get instant AI-powered responses"),
            ("🔍 Smart Search", "Topic-based knowledge retrieval"),
            ("🌤️ Weather Integration", "Real-time weather information"),
            ("💾 Chat History", "Persistent conversation storage")
        ]
        
        for i, (title, desc) in enumerate(features):
            with [col1, col2, col3, col4][i]:
                st.markdown(f"""
                <div style="text-align: center; padding: 1.5rem; border-radius: 0.75rem; background-color: {THEMES[st.session_state.theme]['secondary']};">
                    <div style="font-size: 2rem; margin-bottom: 0.5rem;">{title[0]}</div>
                    <div style="font-weight: 600; margin-bottom: 0.5rem;">{title[2:]}</div>
                    <div style="font-size: 0.9rem; color: #6b7280;">{desc}</div>
                </div>
                """, unsafe_allow_html=True)
        
        return
    
    # Chat interface
    session = st.session_state.current_session
    
    # Chat header
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        st.markdown(f"""
        <div style="display: flex; align-items: center; gap: 12px;">
            <div style="font-size: 1.5rem; font-weight: 600;">{session['title']}</div>
            <div style="background-color: {THEMES[st.session_state.theme]['primary']}20; color: {THEMES[st.session_state.theme]['primary']}; padding: 4px 12px; border-radius: 20px; font-size: 0.8rem; font-weight: 500;">
                {session['topic'].upper()}
            </div>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.metric("Messages", session.get('message_count', 0))
    
    with col3:
        st.metric("Model", session.get('model_used', 'gpt-3.5-turbo').split('-')[-1].upper())
    
    st.divider()
    
    # Chat container
    chat_container = st.container()
    
    with chat_container:
        # Display chat history
        if st.session_state.current_session["id"] in st.session_state.messages:
            messages = st.session_state.messages[st.session_state.current_session["id"]]
            for msg in messages:
                render_chat_message(msg, is_user=not msg['is_bot'])
        else:
            # Welcome message
            welcome_msg = {
                "response": f"""
                Hello! I'm your AI assistant specialized in **{session['topic']}**. 
                
                I can help you with:
                • Answering questions about {session['topic']}
                • Providing detailed explanations
                • Having engaging conversations
                • And much more!
                
                How can I assist you today?
                """,
                "created_at": datetime.now().isoformat(),
                "is_bot": True
            }
            render_chat_message(welcome_msg, is_user=False)
    
    # Chat input
    st.markdown("<div style='height: 20px;'></div>", unsafe_allow_html=True)
    
    input_col1, input_col2 = st.columns([6, 1])
    
    with input_col1:
        user_input = st.text_input(
            "Type your message...",
            key="chat_input",
            label_visibility="collapsed",
            placeholder="Ask me anything... (Press Enter to send)"
        )
    
    with input_col2:
        send_button = st.button("Send", type="primary", use_container_width=True)
    
    # Handle message sending
    if (user_input and st.session_state.get("last_input") != user_input) or send_button:
        if user_input:
            st.session_state.last_input = user_input
            
            # Display user message immediately
            user_msg = {
                "message": user_input,
                "response": user_input,
                "created_at": datetime.now().isoformat(),
                "is_bot": False
            }
            render_chat_message(user_msg, is_user=True)
            
            # Get AI response
            with st.spinner("Thinking..."):
                if st.session_state.streaming:
                    # Streaming response
                    response_container = st.empty()
                    full_response = ""
                    
                    stream_response = send_message(
                        user_input, 
                        session["id"], 
                        stream=True
                    )
                    
                    if stream_response:
                        for line in stream_response.iter_lines():
                            if line:
                                line = line.decode('utf-8')
                                if line.startswith('data: '):
                                    data = json.loads(line[6:])
                                    if 'chunk' in data and data['chunk']:
                                        full_response += data['chunk']
                                        response_container.markdown(f"""
                                        <div class="chat-message assistant-message">
                                            <div class="message-header">
                                                <span style="margin-right: 8px;">🤖</span>
                                                <span>Assistant</span>
                                                <span class="message-time">{datetime.now().strftime('%I:%M %p')}</span>
                                            </div>
                                            <div class="message-content">
                                                {full_response}█
                                            </div>
                                        </div>
                                        """, unsafe_allow_html=True)
                    
                    # Final message without cursor
                    ai_msg = {
                        "response": full_response,
                        "created_at": datetime.now().isoformat(),
                        "is_bot": True
                    }
                    render_chat_message(ai_msg, is_user=False)
                    
                else:
                    # Non-streaming response
                    response = send_message(user_input, session["id"], stream=False)
                    if response:
                        ai_msg = {
                            "response": response["response"],
                            "created_at": datetime.now().isoformat(),
                            "is_bot": True
                        }
                        render_chat_message(ai_msg, is_user=False)
            
            # Refresh chat history
            load_chat_history(session["id"])
            time.sleep(0.5)
            st.rerun()
    
    # Quick actions
    st.markdown("<div style='height: 20px;'></div>", unsafe_allow_html=True)
    
    st.caption("Quick Actions")
    quick_col1, quick_col2, quick_col3, quick_col4 = st.columns(4)
    
    with quick_col1:
        if st.button("🌤️ Weather", use_container_width=True):
            with st.form("weather_form"):
                city = st.text_input("City name")
                if st.form_submit_button("Get Weather"):
                    if city:
                        # Implement weather API call
                        st.info(f"Weather for {city} would appear here")
    
    with quick_col2:
        if st.button("📊 Summary", use_container_width=True):
            st.info("Chat summary would appear here")
    
    with quick_col3:
        if st.button("📋 Export", use_container_width=True):
            st.info("Export functionality")
    
    with quick_col4:
        if st.button("🗑️ Clear", use_container_width=True):
            if st.button("Confirm Clear", type="secondary"):
                st.session_state.chat_history = []
                st.success("Chat cleared")
                time.sleep(1)
                st.rerun()

def render_footer():
    st.markdown("""
    <div style="text-align: center; padding: 2rem 0; color: #6b7280; font-size: 0.9rem;">
        <hr style="border: none; height: 1px; background-color: #e5e7eb; margin: 2rem 0;">
        <div>🤖 ChatGPT Clone Pro v2.0 • Built with FastAPI & Streamlit</div>
        <div style="margin-top: 0.5rem;">
            <a href="#" style="color: #10a37f; text-decoration: none; margin: 0 0.5rem;">Privacy</a> •
            <a href="#" style="color: #10a37f; text-decoration: none; margin: 0 0.5rem;">Terms</a> •
            <a href="#" style="color: #10a37f; text-decoration: none; margin: 0 0.5rem;">Help</a> •
            <a href="#" style="color: #10a37f; text-decoration: none; margin: 0 0.5rem;">Feedback</a>
        </div>
    </div>
    """, unsafe_allow_html=True)

# Main App
def main():
    # Apply theme
    apply_custom_css(st.session_state.theme)
    
    # Check API status
    if not check_api_status():
        st.error("⚠️ Backend API is not running. Please start the server:")
        st.code("python -m app.main", language="bash")
        st.stop()
    
    # Render sidebar
    render_sidebar()
    
    # Main content area
    render_chat_interface()
    
    # Footer
    render_footer()

if __name__ == "__main__":
    main()