@echo off
echo 🚀 Setting up Freefly Bot...

REM Create virtual environment
python -m venv venv
call venv\Scripts\activate

REM Install dependencies
pip install -r requirements.txt

REM Create .env file if it doesn't exist
if not exist .env (
    copy .env.example .env
    echo ⚠️ Please edit .env with your bot token!
)

echo ✅ Setup complete!
echo Run: python main.py
pause