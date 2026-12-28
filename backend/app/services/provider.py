import os
from pathlib import Path
from dotenv import load_dotenv
from fastapi import HTTPException
from langchain_openai import ChatOpenAI
load_dotenv(Path(__file__).resolve().parents[2]/'.env')
def model(schema):
    if not os.getenv('OPENAI_API_KEY'): raise HTTPException(503,'Set OPENAI_API_KEY in backend/.env.')
    return ChatOpenAI(model=os.getenv('OPENAI_MODEL','gpt-4.1-mini'),timeout=85,max_retries=0).with_structured_output(schema,method='function_calling')
