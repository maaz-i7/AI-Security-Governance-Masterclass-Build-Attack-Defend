# Build Your First AI Chat Assistant

Section 2 Lab for **AI Security Foundations**.

In this lab, you build a small AI chat assistant with Streamlit.

The app uses **Ollama by default** so it can run locally. You can also switch to **Gemini** by changing the `.env` file.

## What You Will Build

- A beginner-friendly chat user interface
- A model provider switch
- Local Ollama support
- Optional Gemini support
- A simple system prompt
- A foundation for later security demos

## Start
- cd "C:\Codes\Saviynt\AI Security\ChatBot"
- python -m venv venv
- .\venv\Scripts\Activate.ps1
- python -m pip install -r requirements.txt
- python -m streamlit run app.py --server.port 8502